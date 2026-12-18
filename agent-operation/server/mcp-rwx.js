#!/usr/bin/env node
/*
 * MCP stdio server for the RWX game CLI.
 *
 * One tool (`rwx`) that writes plain-text lines to a game's CLI port, so the game-side chaining
 * added in RwxCommandLine (`&&`, `&&&`, `#`) is reachable. The connection is opened once per run
 * directory and reused, which is what removes the per-command process start.
 *
 * Deliberately not a shell: the line is forwarded verbatim and the game parses it.
 */
'use strict';

const fs = require('fs');
const net = require('net');
const path = require('path');
const readline = require('readline');

const RS = 0x1e;
const SESSION = process.env.RWX_MCP_SESSION || 'rwx-mcp';
const DEFAULT_RUN = process.env.RWX_RUN || 'X:\\game\\RWX-multiagent\\run-001';
const COMMAND_TIMEOUT_MS = Number(process.env.RWX_MCP_TIMEOUT_MS || 60000);
const MAX_TEXT = 24000;
const PROTOCOL_VERSION = '2024-11-05';

const debug = (...args) => {
    if (process.env.RWX_MCP_DEBUG) process.stderr.write('[rwx-mcp] ' + args.join(' ') + '\n');
};

/** One game instance: a single framed connection, reused until it breaks. */
class Game {
    constructor(runDir) {
        this.runDir = runDir;
        this.socket = null;
        this.pending = Buffer.alloc(0);
        this.frames = [];
        this.waiters = [];
        this.queue = Promise.resolve();
    }

    port() {
        const value = fs.readFileSync(path.join(this.runDir, 'port'), 'ascii').trim();
        const port = Number.parseInt(value, 10);
        if (!Number.isInteger(port) || port < 1 || port > 65535) {
            throw new Error(`port file has no usable port: ${value}`);
        }
        return port;
    }

    nextFrame() {
        if (this.frames.length) return Promise.resolve(this.frames.shift());
        return new Promise((resolve, reject) => {
            this.waiters.push({ resolve, reject });
        });
    }

    onData(chunk) {
        this.pending = Buffer.concat([this.pending, chunk]);
        for (;;) {
            const start = this.pending.indexOf(RS);
            if (start < 0) return;
            const end = this.pending.indexOf(RS, start + 1);
            if (end < 0) return;
            const frame = this.pending.subarray(start + 1, end).toString('utf8');
            this.pending = this.pending.subarray(end + 1);
            const waiter = this.waiters.shift();
            if (waiter) waiter.resolve(frame);
            else this.frames.push(frame);
        }
    }

    fail(error) {
        const waiters = this.waiters;
        this.waiters = [];
        for (const waiter of waiters) waiter.reject(error);
    }

    async open() {
        if (this.socket && !this.socket.destroyed) return;
        const port = this.port();
        const socket = net.createConnection({ host: '127.0.0.1', port });
        socket.setNoDelay(true);
        this.socket = socket;
        this.pending = Buffer.alloc(0);
        socket.on('data', (chunk) => this.onData(chunk));
        socket.on('error', (error) => { debug('socket error', error.message); this.fail(error); });
        socket.on('close', () => { debug('socket closed'); this.socket = null; this.fail(new Error('game connection closed')); });
        await new Promise((resolve, reject) => {
            socket.once('connect', resolve);
            socket.once('error', reject);
        });
        socket.write('!!framed\n');
        if ((await this.nextFrame()) !== 'ready') throw new Error('framed handshake failed');
        socket.write(`!!session ${SESSION}\n`);
        if ((await this.nextFrame()) !== 'ready') throw new Error('session handshake failed');
        debug('connected to port', port, 'session', SESSION);
    }

    /** One command, serialised so concurrent tool calls cannot interleave frames. */
    command(line) {
        const run = this.queue.then(() => this.run(line));
        this.queue = run.catch(() => {});
        return run;
    }

    async run(line) {
        await this.open();
        const socket = this.socket;
        socket.write(line.replace(/[\r\n]+/g, ' ') + '\n');
        const timer = new Promise((_, reject) =>
            setTimeout(() => reject(new Error(`no reply within ${COMMAND_TIMEOUT_MS} ms`)), COMMAND_TIMEOUT_MS).unref());
        try {
            return await Promise.race([this.nextFrame(), timer]);
        } catch (error) {
            // A dead or wedged connection must not poison the next call.
            if (this.socket === socket) {
                this.socket = null;
                socket.destroy();
            }
            throw error;
        }
    }
}

const games = new Map();

function gameFor(runDir) {
    const key = path.resolve(runDir);
    if (!games.has(key)) games.set(key, new Game(key));
    return games.get(key);
}

function truncate(text) {
    if (text.length <= MAX_TEXT) return text;
    return text.slice(0, MAX_TEXT) + `\n… truncated (${text.length - MAX_TEXT} more characters)`;
}

const TOOL = {
    name: 'rwx',
    description:
        'Run RWX game CLI commands over one persistent connection to a game instance. '
        + 'Plain text; the game parses it and supports `A && B` (B only when A succeeded, stopping '
        + 'at the first error), `A &&& B` (same, after the world has moved on or 1000 ms elapsed), '
        + '`A &&&1500 B` (explicit wait cap) and `#` comments. Replies of chained commands are '
        + 'concatenated in order. Use `rwx-help` for the command catalog.',
    inputSchema: {
        type: 'object',
        properties: {
            command: {
                type: 'string',
                description: 'The CLI line, e.g. "rwx-game-state --summary && rwx-ping".',
            },
            run: {
                type: 'string',
                description:
                    'Run directory of the game instance. Defaults to the RWX_RUN environment '
                    + 'variable, which the evaluation launcher pins to the run it just created.',
            },
        },
        required: ['command'],
    },
};

function reply(id, result) {
    process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id, result }) + '\n');
}

function replyError(id, code, message) {
    process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id, error: { code, message } }) + '\n');
}

/** In-flight tool calls; stdin closing must not drop one that is still waiting for a reply. */
let active = 0;
let closing = false;

async function callTool(id, params) {
    const args = (params && params.arguments) || {};
    const command = typeof args.command === 'string' ? args.command.trim() : '';
    if (!command) {
        reply(id, { content: [{ type: 'text', text: 'error: empty command' }], isError: true });
        return;
    }
    if (command.includes('\t')) {
        reply(id, {
            content: [{ type: 'text', text: 'error: a tab selects the base64 transport, which cannot chain; send plain text' }],
            isError: true,
        });
        return;
    }
    const runDir = args.run || DEFAULT_RUN;
    active++;
    try {
        const text = await gameFor(runDir).command(command);
        const failed = text.startsWith('error:');
        reply(id, { content: [{ type: 'text', text: truncate(text) }], isError: failed });
    } catch (error) {
        reply(id, {
            content: [{ type: 'text', text: `error: ${error.message} (run ${runDir})` }],
            isError: true,
        });
    } finally {
        active--;
        if (closing && active === 0) process.exit(0);
    }
}

function handle(message) {
    const { id, method, params } = message;
    if (method === undefined) return; // a response, not a request
    switch (method) {
        case 'initialize':
            reply(id, {
                protocolVersion: (params && params.protocolVersion) || PROTOCOL_VERSION,
                capabilities: { tools: {} },
                serverInfo: { name: 'rwx', version: '1.0.0' },
            });
            return;
        case 'notifications/initialized':
        case 'notifications/cancelled':
            return;
        case 'ping':
            reply(id, {});
            return;
        case 'tools/list':
            reply(id, { tools: [TOOL] });
            return;
        case 'tools/call':
            callTool(id, params).catch((error) => replyError(id, -32603, error.message));
            return;
        default:
            if (id !== undefined) replyError(id, -32601, `method not found: ${method}`);
    }
}

const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on('line', (line) => {
    const text = line.trim();
    if (!text) return;
    let message;
    try {
        message = JSON.parse(text);
    } catch (error) {
        debug('unparseable line', text.slice(0, 120));
        return;
    }
    try {
        handle(message);
    } catch (error) {
        if (message.id !== undefined) replyError(message.id, -32603, error.message);
    }
});
rl.on('close', () => {
    closing = true;
    if (active === 0) process.exit(0);
});

debug('listening on stdio, default run', DEFAULT_RUN);
