package com.corrodinggames.rts.game.ai.custom.rwx_cli_tool;

import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/** Local command terminal, loopback command protocol, and command dispatch for RWX. */
public final class RwxCliTool implements AutoCloseable {
    /**
     * Clients are served on a small pool: a single long-running command (a 10-minute
     * {@code step}, a stalled socket) used to block the accept loop, so every other caller —
     * including the PowerShell terminal — waited behind it.
     *
     * <p>8 lets one match host several cooperating agents plus a human/monitor connection.
     * More clients than threads are refused with {@code too many concurrent CLI clients}
     * instead of queueing silently; the command stream itself is still serialised on the
     * game thread, so raising this only buys headroom, not throughput.
     */
    private static final int MAX_CLIENT_THREADS = 8;
    /** Connection identity for the "one session, two consumers" note; 0 is never used. */
    private static final java.util.concurrent.atomic.AtomicLong CONNECTION_IDS =
            new java.util.concurrent.atomic.AtomicLong();

    private final ServerSocket listener;
    private final ExecutorService clients;
    private final RwxCliPortFile portFile;
    private final int port;
    private final RwxCliCommandCapture commandCapture;
    private final RwxEventStream eventStream;
    /** Null when the host has no local-game service: replies then never carry an alert block. */
    private final RwxDelivery delivery;

    private RwxCliTool(ServerSocket listener, ExecutorService clients,
                       RwxCliPortFile portFile, int port, RwxCliCommandCapture commandCapture,
                       RwxEventStream eventStream, RwxDelivery delivery) {
        this.listener = listener;
        this.clients = clients;
        this.portFile = portFile;
        this.port = port;
        this.commandCapture = commandCapture;
        this.eventStream = eventStream;
        this.delivery = delivery;
    }

    private static boolean stdioForcedUtf8;

    /**
     * 把本进程的 stdout/stderr 固定为 UTF-8。
     *
     * <p>Windows 上 JVM 默认按系统代码页写标准输出（简体中文是 GBK），日志被 Python 等工具
     * 按 UTF-8 读取时，中文就会变成 “ȫ��” 这类乱码。回环 socket 回复本来就是 UTF-8，
     * 这里让进程日志与命令行回显也保持一致。首次调用生效，后续调用忽略。</p>
     */
    public static synchronized void forceUtf8Stdio() {
        if (stdioForcedUtf8) return;
        stdioForcedUtf8 = true;
        try {
            System.setOut(new java.io.PrintStream(
                    new java.io.FileOutputStream(java.io.FileDescriptor.out), true,
                    StandardCharsets.UTF_8));
            System.setErr(new java.io.PrintStream(
                    new java.io.FileOutputStream(java.io.FileDescriptor.err), true,
                    StandardCharsets.UTF_8));
        } catch (RuntimeException ignored) {
            // 宿主已经拿走标准流时保持原样。
        }
    }

    /** Starts the loopback command endpoint and opens the Windows command terminal when available. */
    public static RwxCliTool start(RwxCliCommandExecutor executor) throws IOException {
        return start(executor, defaultCommandTerminal(), null);
    }

    public static RwxCliTool start(RwxCliCommandExecutor executor, boolean commandTerminal) throws IOException {
        return start(executor, commandTerminal, null);
    }

    /** Endpoint with incremental alert delivery: every reply carries unseen important events. */
    public static RwxCliTool start(RwxCliCommandExecutor executor, RwxDelivery delivery) throws IOException {
        return start(executor, defaultCommandTerminal(), delivery);
    }

    private static boolean defaultCommandTerminal() {
        return !Boolean.getBoolean("java.awt.headless")
                && Boolean.parseBoolean(System.getProperty("rwx.cli.terminal", "true"));
    }

    public static RwxCliTool start(RwxCliCommandExecutor executor, boolean commandTerminal,
                                   RwxDelivery delivery) throws IOException {
        forceUtf8Stdio();
        ServerSocket listener = new ServerSocket(0, 16, InetAddress.getLoopbackAddress());
        int port = listener.getLocalPort();
        ExecutorService clients = Executors.newFixedThreadPool(MAX_CLIENT_THREADS, task -> {
            Thread worker = new Thread(task, "RWX-cli-client");
            worker.setDaemon(true);
            return worker;
        });
        RwxCliCommandCapture commandCapture = RwxCliCommandCapture.open(repoRoot(), port);
        Thread thread = new Thread(() -> serve(listener, executor, clients, commandCapture, delivery),
                "RWX-cli-tool-" + port);
        thread.setDaemon(true);
        thread.start();
        String explicit = System.getProperty("rwx.cli.portFile", System.getenv("RWX_CLI_PORT_FILE"));
        java.nio.file.Path target = explicit == null || explicit.isBlank()
                ? repoRoot().resolve("agent-operation/tmp/port") : java.nio.file.Path.of(explicit);
        RwxCliPortFile portFile;
        try {
            portFile = new RwxCliPortFile(target, port);
        } catch (IOException error) {
            listener.close();
            clients.shutdownNow();
            commandCapture.close();
            throw error;
        }
        RwxEventStream eventStream;
        try {
            eventStream = RwxEventStream.start(target.toAbsolutePath().resolveSibling("events-port"));
        } catch (IOException error) {
            portFile.close(); listener.close(); clients.shutdownNow(); commandCapture.close();
            throw new IOException("Cannot start RWX event service: " + error.getMessage(), error);
        }
        System.out.println("RWX_CLI_TOOL_READY port=" + port + " host=127.0.0.1"
                + " portFile=" + portFile.primaryPath() + " instancePortFile=" + portFile.instancePath()
                + " alertDelivery=" + (delivery == null ? "none" : delivery.level())
                // One line an operator can read to know whether this run may enter the leaderboard,
                // and which evaluation tier it belongs to.
                + " speedProfile=" + RwxSpeedProfile.active().id()
                + " leaderboardEligible=" + RwxSpeedProfile.active().leaderboardEligible()
                + " " + RwxTier.active().summary());
        if (commandTerminal) openCommandTerminal(port);
        RwxCliTool tool = new RwxCliTool(listener, clients, portFile, port, commandCapture, eventStream,
                delivery);
        Runtime.getRuntime().addShutdownHook(new Thread(tool::close, "RWX-cli-shutdown"));
        return tool;
    }

    @Override
    public void close() {
        // The replay has to be finalized before anything else: a truncated recording cannot be
        // opened again, and the evidence is worth little if the match cannot be watched back.
        RwxReplayShutdown.finalizeQuietly();
        clients.shutdownNow();
        try {
            listener.close();
        } catch (IOException ignored) {
        }
        portFile.close();
        commandCapture.close();
        eventStream.close();
        evaluate.utils.EngineEvidence.close("process_exit");
    }

    /** Walks up from the working directory to the checkout root (marker: settings.gradle.kts). */
    /** Repository root used for port files, recordings and default evaluation evidence. */
    public static java.nio.file.Path repoRoot() {
        String configured = System.getProperty("rwx.repoDir");
        if (configured != null && !configured.isBlank()) {
            java.nio.file.Path path = java.nio.file.Path.of(configured).toAbsolutePath().normalize();
            if (java.nio.file.Files.isRegularFile(path.resolve("settings.gradle.kts"))) return path;
        }
        java.nio.file.Path current = java.nio.file.Path.of(System.getProperty("launch.dir", "")).toAbsolutePath().normalize();
        for (int depth = 0; depth < 8 && current != null; depth++) {
            if (java.nio.file.Files.isRegularFile(current.resolve("settings.gradle.kts"))) {
                return current;
            }
            current = current.getParent();
        }
        return java.nio.file.Path.of(System.getProperty("launch.dir", "")).toAbsolutePath().normalize();
    }

    private static void serve(ServerSocket listener, RwxCliCommandExecutor executor,
                              ExecutorService clients, RwxCliCommandCapture commandCapture,
                              RwxDelivery delivery) {
        while (!listener.isClosed()) {
            Socket client;
            try {
                client = listener.accept();
            } catch (IOException error) {
                if (!listener.isClosed()) {
                    System.err.println("RWX CLI tool accept failed: " + error.getMessage());
                }
                continue;
            }
            try {
                clients.submit(() -> serveClient(client, executor, commandCapture, delivery));
            } catch (RejectedExecutionException saturated) {
                // Refuse politely instead of running inline (which would re-serialise the loop)
                // or leaking a socket nobody will ever read.
                try (Socket rejected = client) {
                    rejected.getOutputStream().write(
                            ("error: too many concurrent CLI clients (limit " + MAX_CLIENT_THREADS
                                    + ")\n").getBytes(StandardCharsets.UTF_8));
                } catch (IOException ignored) {
                    // The client went away before it could be told; nothing to do.
                }
            }
        }
    }

    private static void serveClient(Socket client, RwxCliCommandExecutor executor,
                                    RwxCliCommandCapture commandCapture, RwxDelivery delivery) {
        try (Socket socket = client;
             java.io.PushbackInputStream rawInput = new java.io.PushbackInputStream(
                     new java.io.BufferedInputStream(socket.getInputStream()), 1);
             PrintWriter output = new PrintWriter(new OutputStreamWriter(socket.getOutputStream(), StandardCharsets.UTF_8), true)) {
            socket.setTcpNoDelay(true);
            String line;
            // A persistent client ("!!framed") gets length-independent replies: each answer is
            // wrapped in ASCII RS (0x1E), so multi-line output needs no trailing marker and the
            // client never has to reconnect per command. One-shot clients keep the old
            // line-per-command behaviour.
            boolean framed = false;
            // Logical identity for alert delivery. A connection may pin its own with
            // "!!session <id>"; a one-shot caller passes --session on the command itself.
            String session = RwxDelivery.DEFAULT_SESSION;
            long connection = CONNECTION_IDS.incrementAndGet();
            while ((line = readCommandLine(rawInput)) != null) {
                if (line.trim().equals(FRAMED_HANDSHAKE)) {
                    framed = true;
                    output.print(FRAMED_READY);
                    output.flush();
                    continue;
                }
                if (line.trim().startsWith(SESSION_HANDSHAKE)) {
                    String requested = line.trim().substring(SESSION_HANDSHAKE.length()).trim();
                    if (!RwxCliTool.validSession(requested)) {
                        output.print(framed ? RECORD_SEPARATOR + "error: invalid session id"
                                + RECORD_SEPARATOR : "error: invalid session id");
                        output.flush();
                        continue;
                    }
                    session = requested;
                    output.print(framed ? RECORD_SEPARATOR + "ready" + RECORD_SEPARATOR
                            : "ok: session=" + session);
                    output.flush();
                    continue;
                }
                commandCapture.receive(line);
                var microRequest = com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.received(line);
                String message = handle(line, executor, delivery, session, connection);
                com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.replied(microRequest, message);
                if (framed) {
                    output.print(RECORD_SEPARATOR);
                    output.print(message.replace(RECORD_SEPARATOR, ' '));
                    output.print(RECORD_SEPARATOR);
                    output.flush();
                } else {
                    output.println(message);
                }
            }
        } catch (IOException error) {
            System.err.println("RWX CLI tool client failed: " + error.getMessage());
        }
    }

    /** A session id ends up in logs and evidence, so it is restricted to a safe alphabet. */
    static boolean validSession(String session) {
        if (session == null || session.isBlank() || session.length() > 64) return false;
        for (int index = 0; index < session.length(); index++) {
            char ch = session.charAt(index);
            boolean ok = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9')
                    || ch == '-' || ch == '_' || ch == '.' || ch == ':';
            if (!ok) return false;
        }
        return true;
    }

    /**
     * Reads one UTF-8 command line from the socket.
     *
     * <p>Replies are always UTF-8. Input is decoded strictly as UTF-8 first; a client on a Chinese
     * Windows console that still writes GBK is decoded with GBK instead of producing replacement
     * characters. This keeps old hand-typed terminals working without ever emitting non-UTF-8
     * replies.</p>
     */
    private static String readCommandLine(java.io.PushbackInputStream input) throws IOException {
        java.io.ByteArrayOutputStream buffer = new java.io.ByteArrayOutputStream(128);
        boolean any = false;
        while (true) {
            int value = input.read();
            if (value < 0) {
                if (!any) return null;
                break;
            }
            any = true;
            if (value == '\n') break;
            if (value == '\r') {
                // CRLF ends the line and consumes the LF; a lone CR ends it too, leaving the next
                // byte for the following command.
                int next = input.read();
                if (next >= 0 && next != '\n') input.unread(next);
                break;
            }
            buffer.write(value);
        }
        byte[] bytes = buffer.toByteArray();
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                    .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
                    .decode(java.nio.ByteBuffer.wrap(bytes)).toString()
                    .replaceFirst("^\\uFEFF", "");
        } catch (java.nio.charset.CharacterCodingException notUtf8) {
            return new String(bytes, java.nio.charset.Charset.forName("GBK"))
                    .replaceFirst("^\\uFEFF", "");
        }
    }

    /** First line a persistent client sends; server answers {@link #FRAMED_READY}. */
    private static final String FRAMED_HANDSHAKE = "!!framed";
    /** {@code !!session <id>} pins the alert-delivery identity of a persistent connection. */
    private static final String SESSION_HANDSHAKE = "!!session";
    private static final char RECORD_SEPARATOR = '\u001e';
    private static final String FRAMED_READY = RECORD_SEPARATOR + "ready" + RECORD_SEPARATOR;

    /**
     * Transport entry point: one received line in, one reply out.
     *
     * <p>Also the latency-evidence boundary. The receipt stamp is taken before parsing so a slow
     * parse is visible, and the game clock is read directly instead of through the game thread —
     * a round trip to measure a round trip would change the number being measured.</p>
     */
    private static String handle(String line, RwxCliCommandExecutor executor, RwxDelivery delivery,
                                 String session, long connection) {
        // A tab means the canonical command\tbase64 transport, which carries exactly one command by
        // construction. Chaining therefore exists only for a plain-text line on the raw socket.
        if (line.indexOf('\t') >= 0) {
            return executeOne(line, executor, delivery, session, connection);
        }
        java.util.List<RwxCommandLine.Segment> segments = RwxCommandLine.segments(line);
        if (segments.size() <= 1) {
            // An ordinary line: same path as before, plus a stripped trailing comment. A line that
            // was only a comment carries nothing to run, so it reports the existing empty-command error.
            return executeOne(segments.isEmpty() ? "" : segments.get(0).text,
                    executor, delivery, session, connection);
        }
        StringBuilder reply = new StringBuilder();
        boolean failed = false;
        int done = 0;
        for (RwxCommandLine.Segment segment : segments) {
            if (failed) break;
            if (segment.operator == RwxCommandLine.Operator.SETTLE) settle(segment.settleMillis);
            String one = executeOne(segment.text, executor, delivery, session, connection);
            if (reply.length() > 0) reply.append('\n');
            reply.append(one);
            done++;
            failed = one != null && one.startsWith("error:");
        }
        if (failed && done < segments.size()) reply.append('\n').append(skipped(done, segments));
        return reply.toString();
    }

    /**
     * Explicit aftermath of a {@code &&} stop.
     *
     * <p>Without this line a chain that stops early looks exactly like a chain that finished: the
     * caller sees one error and no sign that the rest of the line never ran, which is how a failed
     * build silently swallows the orders quoted after it. The count and the skipped text are the
     * whole point, so they are always printed.</p>
     */
    static String skipped(int done, List<RwxCommandLine.Segment> segments) {
        int total = segments.size(), missing = total - done;
        StringBuilder text = new StringBuilder();
        text.append("note: `&&` chain stopped after command ").append(done).append('/').append(total)
                .append("; ").append(missing).append(" later command(s) were NOT run:");
        int shown = 0;
        for (RwxCommandLine.Segment segment : segments.subList(done, segments.size())) {
            if (shown == MAX_SKIPPED_SHOWN) {
                text.append(" …and ").append(missing - shown).append(" more");
                break;
            }
            String one = segment.text.trim();
            text.append("\n  ").append(shown + 1).append(". ")
                    .append(one.length() <= MAX_SKIPPED_CHARS
                            ? one : one.substring(0, MAX_SKIPPED_CHARS) + "…");
            shown++;
        }
        text.append("\nrun them as their own commands to get their real receipts");
        return text.toString();
    }

    /** Longest skipped command echoed back; the tail stays out so one line cannot flood a reply. */
    private static final int MAX_SKIPPED_CHARS = 100;
    /** Skipped commands listed by name before the reply switches to a count. */
    private static final int MAX_SKIPPED_SHOWN = 6;

    /**
     * One command plus its latency record.
     *
     * <p>A chain runs this once per segment, so the evidence keeps one row per command instead of
     * one per line — a chained line is several commands, and each has its own receipt.</p>
     */
    private static String executeOne(String line, RwxCliCommandExecutor executor, RwxDelivery delivery,
                                     String session, long connection) {
        long receivedWall = System.currentTimeMillis();
        int receivedGame = RwxDeliveryTrace.gameMillis();
        // {session, command, channel} as resolved by dispatchOne; null until known.
        String[] traced = new String[3];
        String reply;
        try {
            reply = dispatchOne(line, executor, delivery, session, traced, connection);
        } catch (RuntimeException | Error error) {
            RwxDeliveryTrace.command(orDefault(traced[0], session), orDefault(traced[1], ""), receivedWall,
                    receivedGame, orDefault(traced[2], "none"), true);
            throw error;
        }
        RwxDeliveryTrace.command(orDefault(traced[0], session), orDefault(traced[1], ""), receivedWall,
                receivedGame, orDefault(traced[2], "none"), reply != null && reply.startsWith("error:"));
        return reply;
    }

    /**
     * Releases one {@code &&&} contract: returns as soon as the world has moved on, or after
     * {@code millis} at the latest.
     *
     * <p>"Moved on" depends on where we are. With no match loaded there is nothing to step, so the
     * wait ends when a match becomes active — that is what makes
     * {@code rwx-battleroom-start --record &&& rwx-game-replay-status} wait for the level to load
     * instead of reading the pre-start state. With a match already active the wait ends when its
     * game clock advances, i.e. after one simulation step; a paused match therefore waits out the
     * cap, which is the honest answer because nothing stepped.</p>
     *
     * <p>The cap is the only exit in the menu or while a map is still loading, where neither
     * signal can fire.</p>
     */
    private static void settle(int millis) {
        com.corrodinggames.rts.gameFramework.GameEngine engine =
                com.corrodinggames.rts.gameFramework.GameEngine.getInstance();
        boolean wasActive = activeGame(engine);
        int before = engine == null ? 0 : engine.gameTimeMillis;
        long deadline = System.currentTimeMillis() + Math.max(1, millis);
        while (System.currentTimeMillis() < deadline) {
            engine = com.corrodinggames.rts.gameFramework.GameEngine.getInstance();
            if (wasActive) {
                if (engine != null && engine.gameTimeMillis != before) return;
            } else if (activeGame(engine)) {
                return;
            }
            try {
                Thread.sleep(10L);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    /** Same test the match recorder uses, so "active" means one thing across the CLI. */
    private static boolean activeGame(com.corrodinggames.rts.gameFramework.GameEngine engine) {
        return engine != null && engine.hasLoadedLevel && !engine.isStopped && !engine.isMenuBackgroundMap
                && (engine.networkEngine == null || !engine.networkEngine.networkGameActive
                    || engine.networkEngine.gameHasBeenStarted);
    }

    private static String orDefault(String value, String fallback) {
        return value == null ? fallback : value;
    }

    private static String dispatchOne(String line, RwxCliCommandExecutor executor, RwxDelivery delivery,
                                      String session, String[] traced, long connection) {
        try {
            String normalized = line.trim().replaceFirst("^\\uFEFF", "");
            String command;
            java.util.List<String> arguments;
            int separator = normalized.indexOf('\t');
            if (separator >= 0) {
                // Canonical transport: tab + base64 argv, so values may contain spaces.
                command = normalized.substring(0, separator).trim().toLowerCase();
                arguments = decodeArguments(normalized.substring(separator + 1));
            } else {
                // Plain-text fallback for a hand-typed line or a simpler client. Quotes group a
                // value containing spaces, exactly as help.md documents.
                java.util.List<String> parts = RwxCommandLine.split(normalized);
                command = parts.isEmpty() ? "" : parts.get(0).toLowerCase();
                arguments = parts.isEmpty() ? java.util.Collections.<String>emptyList()
                        : parts.subList(1, parts.size());
            }
            if (command.isEmpty()) {
                throw new IllegalArgumentException("empty command");
            }
            traced[1] = command;
            // --session is transport-level: strip it before any command validates its own options.
            java.util.List<String> argv = new java.util.ArrayList<>(arguments);
            for (int index = 0; index < argv.size(); index++) {
                String token = argv.get(index);
                if ("--session".equalsIgnoreCase(token)) {
                    if (index + 1 >= argv.size()) throw new IllegalArgumentException("--session requires a value");
                    session = argv.get(index + 1);
                    argv.remove(index + 1);
                    argv.remove(index);
                    index--;
                } else if (token.toLowerCase(java.util.Locale.ROOT).startsWith("--session=")) {
                    session = token.substring("--session=".length());
                    argv.remove(index);
                    index--;
                }
            }
            if (!validSession(session)) {
                throw new IllegalArgumentException("--session must be 1-64 characters of A-Z a-z 0-9 - _ . :");
            }
            traced[0] = session;
            // `--flag=value` is folded into the engine's two-token form once, here, so the four
            // independent argument parsers in this package accept it without changing.
            java.util.List<String> folded = new java.util.ArrayList<>(argv.size() + 2);
            for (String token : argv) {
                int equals = token.startsWith("--") ? token.indexOf('=') : -1;
                if (equals > 2) {
                    folded.add(token.substring(0, equals));
                    folded.add(token.substring(equals + 1));
                } else {
                    folded.add(token);
                }
            }
            arguments = folded;
            RwxCliCommands.Command registered = RwxCliCommands.find(command);
            if (!com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.allowed(registered)) {
                var micro = com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.current();
                // The session owns its rejection vocabulary: CASE2 writes a violation, the others
                // keep the stock "unknown command" reply (and CASE1 keeps the turn-track message).
                if (micro != null && micro.session != null)
                    return decorateReply(micro.session.rejectCommand(command, arguments), delivery, session,
                            registered, arguments, traced, connection);
                return decorateReply(micro == null ? "error: unknown command"
                        : com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.error("unknown command"),
                        delivery, session, registered, arguments, traced, connection);
            }
            if (registered == null) {
                if (com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.current() != null)
                    return decorateReply(com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.error(
                            "unknown command"), delivery, session, null, arguments, traced, connection);
                return "error: unknown command '" + command + "' (send: "
                        + RwxCliCommands.Command.HELP.commandName() + ")";
            }
            if (registered.domain() == RwxCliCommands.Domain.MICRO
                    || (com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.current() != null
                    && registered == RwxCliCommands.Command.PING)) {
                return decorateReply(com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.execute(
                        registered, arguments), delivery, session, registered, arguments, traced, connection);
            }
            // A case that whitelists full-game observations (CASE3/CASE4) owns them too: the global
            // executor is isolated while a micro case is running, so route them through the session.
            if (com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.current() != null
                    && com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.current().session != null) {
                return decorateReply(com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.execute(
                        registered, arguments), delivery, session, registered, arguments, traced, connection);
            }
            if (registered == RwxCliCommands.Command.PING) return "pong";
            if (registered == RwxCliCommands.Command.HELP) return helpDocument(arguments);

            evaluate.utils.EngineEvidence.beginRequest(command, arguments);
            String message;
            try {
                message = executor.execute(registered, arguments);
            } catch (Exception error) {
                evaluate.utils.EngineEvidence.endRequest("error: " + describe(error), error);
                throw error;
            }
            evaluate.utils.EngineEvidence.endRequest(message);
            // The alert digest is appended at the transport boundary, so every command that reaches
            // the game carries it and no command implementation has to know about delivery.
            message = decorateReply(message, delivery, session, registered, arguments, traced, connection);
            System.out.println(message);
            return message;
        } catch (Exception error) {
            Throwable effective = unwrap(error);
            if (com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.isolated())
                return com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.error(describe(error));
            // Validation errors are expected; anything else is a bug. Keep the reply short but
            // put the stack into the run log so it can be traced (e.g. the sampler NPE showed
            // only "NullPointerException" on the terminal).
            if (!(effective instanceof IllegalArgumentException)
                    && !(effective instanceof IllegalStateException)
                    && !(effective instanceof UnsupportedOperationException)) {
                System.err.println("RWX CLI command failed: " + line.trim());
                effective.printStackTrace();
                return "error: " + describe(error) + " (" + effective.getClass().getSimpleName()
                        + "; stack trace in the game log)";
            }
            return "error: " + describe(error);
        }
    }

    /**
     * Attaches the alert digest to one reply and records which event channel that reply used.
     *
     * <p>Micro cases go through here as well: their replies are either single JSON objects (the
     * digest becomes an extra field, so {@code json.loads} keeps working) or text that only ever
     * gains a trailing block. Level L0 disables the whole thing.</p>
     */
    private static String decorateReply(String reply, RwxDelivery delivery, String session,
                                        RwxCliCommands.Command registered, java.util.List<String> arguments,
                                        String[] traced, long connection) {
        String plain = reply;
        if (delivery != null) reply = delivery.decorate(session, registered, arguments, reply, connection);
        traced[2] = reply != null && !reply.equals(plain) ? "auto" : eventChannel(registered, arguments);
        return reply;
    }

    /**
     * Which event channel a reply carried by itself, for the latency evidence. {@code auto} is set
     * by the caller when the alert block was attached; this only names the explicit readers.
     */
    private static String eventChannel(RwxCliCommands.Command command, java.util.List<String> arguments) {
        if (command == null) return "none";
        if (command == RwxCliCommands.Command.STATE) return "state";
        if (command == RwxCliCommands.Command.EVENTS) {
            for (String argument : arguments) {
                if (argument != null && (argument.equalsIgnoreCase("--since")
                        || argument.toLowerCase(java.util.Locale.ROOT).startsWith("--since="))) {
                    return "events-since";
                }
            }
            return "events";
        }
        return "none";
    }

    private static Throwable unwrap(Throwable error) {
        Throwable cause = error;
        while (cause != null
                && (cause instanceof java.util.concurrent.ExecutionException
                || cause instanceof java.util.concurrent.CompletionException)
                && cause.getCause() != null) {
            cause = cause.getCause();
        }
        return cause == null ? error : cause;
    }

    /**
     * Flattens the async wrapper exceptions added by {@code CompletableFuture} so the terminal
     * shows the real message instead of {@code java.lang.IllegalArgumentException: ...}.
     */
    private static String describe(Throwable error) {
        Throwable effective = unwrap(error);
        String message = effective.getMessage();
        if (message == null || message.trim().isEmpty()) {
            message = effective.getClass().getSimpleName();
        }
        return message;
    }

    /** Help text filtered by numbered heading or module flag; no arguments show the manual. */
    static String helpDocument(java.util.List<String> arguments) {
        String document;
        try (java.io.InputStream input = RwxCliTool.class.getResourceAsStream("help.md")) {
            if (input == null) {
                return "error: help.md is not bundled; see agent-operation/help.md";
            }
            document = new String(input.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException error) {
            return "error: unable to read help: " + error.getMessage();
        }

        return helpDocument(document, arguments);
    }

    /** Uses the same parser for the bundled manual and documents supplied by tests. */
    static String helpDocument(String document, java.util.List<String> arguments) {
        return helpDocument(document, arguments, "rwx-help");
    }

    /** Same parser/binding as the bundled manual, with the owning command in error hints. */
    public static String helpDocument(String document, java.util.List<String> arguments, String helpCommand) {
        java.util.List<HelpSection> sections = helpSections(document);
        if (sections.isEmpty()) return document.trim();

        java.util.Set<String> selectedIds = new java.util.LinkedHashSet<>();
        java.util.Set<String> selectedModules = new java.util.LinkedHashSet<>();
        boolean list = false;
        int depth = 1;
        for (int index = 0; index < arguments.size(); index++) {
            String raw = arguments.get(index);
            String argument = raw == null ? "" : raw.trim();
            if (argument.isEmpty()) continue;
            if ("--list".equalsIgnoreCase(argument) || "list".equalsIgnoreCase(argument)) {
                if (list) return "error: specify --list only once";
                list = true;
                if (index + 1 < arguments.size()) {
                    String next = arguments.get(index + 1);
                    if (next != null && next.trim().matches("[+-]?\\d+")) {
                        java.math.BigInteger requested = new java.math.BigInteger(next.trim());
                        if (requested.signum() <= 0) {
                            return "error: --list depth must be a positive integer";
                        }
                        depth = requested.min(java.math.BigInteger.valueOf(Integer.MAX_VALUE)).intValue();
                        index++;
                    }
                }
                continue;
            }
            String name = argument.startsWith("--") ? argument.substring(2) : argument;
            HelpSection match = null;
            for (HelpSection section : sections) {
                if (section.id.equals(name)
                        || (!section.flag.isEmpty() && section.flag.equalsIgnoreCase(name))) {
                    match = section;
                    break;
                }
            }
            if (match == null) {
                return "error: unknown help section '" + argument + "' (use: " + helpCommand + " --list)";
            }
            if (match.id.equals(name)) selectedIds.add(match.id);
            else selectedModules.add(match.id);
        }

        java.util.Set<String> selected = selectedIds.isEmpty() ? selectedModules : selectedIds;
        if (list) return helpSectionList(sections, selected, depth);
        if (selected.isEmpty()) return document.trim();
        StringBuilder output = new StringBuilder();
        int coveredEnd = -1;
        for (HelpSection section : sections) {
            if (!selected.contains(section.id) || section.start < coveredEnd) continue;
            if (output.length() > 0) output.append("\n\n");
            output.append(document.substring(section.start, section.end).trim());
            coveredEnd = section.end;
        }
        return output.toString();
    }

    private static String helpSectionList(java.util.List<HelpSection> sections,
                                          java.util.Set<String> selected, int depth) {
        StringBuilder output = new StringBuilder();
        int selectedEnd = -1;
        for (HelpSection section : sections) {
            if (selected.contains(section.id)) selectedEnd = Math.max(selectedEnd, section.end);
            if (!selected.isEmpty() && section.start >= selectedEnd) continue;
            if (section.depth > depth) continue;
            if (output.length() > 0) output.append('\n');
            output.append("  ".repeat(section.depth - 1))
                    .append(section.heading.replaceFirst("^#+\\s+", ""));
        }
        return output.toString();
    }

    private static final class HelpSection {
        final String id;
        final String flag;
        final String heading;
        final int depth;
        final int start;
        int end;

        HelpSection(String id, String flag, String heading, int depth, int start, int end) {
            this.id = id;
            this.flag = flag;
            this.heading = heading;
            this.depth = depth;
            this.start = start;
            this.end = end;
        }
    }

    /** Document order is DFS order; each section ends at the next sibling or ancestor. */
    private static java.util.List<HelpSection> helpSections(String document) {
        java.util.List<HelpSection> sections = new java.util.ArrayList<>();
        java.util.Deque<HelpSection> ancestors = new java.util.ArrayDeque<>();
        java.util.regex.Pattern headingPattern = java.util.regex.Pattern
                .compile("^(#{2,})[ \\t]+(\\d+(?:\\.\\d+)*)(?:\\.)?[ \\t]+(.+)$");
        java.util.regex.Pattern fencePattern = java.util.regex.Pattern
                .compile("^ {0,3}(`{3,}|~{3,})(.*)$");
        java.util.regex.Matcher lines = java.util.regex.Pattern
                .compile("(?m)^([^\\r\\n]*)(?:\\r?\\n|$)")
                .matcher(document);
        char fenceChar = 0;
        int fenceLength = 0;
        while (lines.find()) {
            String line = lines.group(1);
            java.util.regex.Matcher fence = fencePattern.matcher(line);
            if (fence.matches()) {
                String marker = fence.group(1);
                if (fenceChar == 0) {
                    fenceChar = marker.charAt(0);
                    fenceLength = marker.length();
                } else if (marker.charAt(0) == fenceChar && marker.length() >= fenceLength
                        && fence.group(2).isBlank()) {
                    fenceChar = 0;
                }
                continue;
            }
            if (fenceChar != 0) continue;
            java.util.regex.Matcher heading = headingPattern.matcher(line);
            if (!heading.matches()) continue;
            int depth = heading.group(1).length() - 1;
            while (!ancestors.isEmpty() && ancestors.peek().depth >= depth) {
                ancestors.pop().end = lines.start();
            }
            String flag = "";
            if (depth == 1) {
                java.util.regex.Matcher alias = java.util.regex.Pattern.compile("^([A-Za-z]+)\\b")
                        .matcher(heading.group(3));
                if (alias.find()) flag = alias.group(1).toLowerCase(java.util.Locale.ROOT);
            }
            HelpSection section = new HelpSection(heading.group(2), flag, line.trim(), depth,
                    lines.start(), document.length());
            sections.add(section);
            ancestors.push(section);
        }
        return sections;
    }

    /** Decodes the lossless argv representation emitted by the PowerShell terminal helpers. */
    private static java.util.List<String> decodeArguments(String encoded) {
        if (encoded.isEmpty()) return java.util.Collections.emptyList();
        String[] values = encoded.split(",", -1);
        java.util.List<String> arguments = new java.util.ArrayList<>(values.length);
        for (String value : values) {
            arguments.add(new String(Base64.getDecoder().decode(value), StandardCharsets.UTF_8));
        }
        return arguments;
    }

    private static void openCommandTerminal(int port) {
        if (!System.getProperty("os.name", "").toLowerCase().contains("windows")) {
            return;
        }
        String script = """
                $Host.UI.RawUI.WindowTitle = 'RWX Command Terminal'
                function Invoke-RwxCommand([string]$command, [Parameter(ValueFromRemainingArguments=$true)][string[]]$arguments) {
                  $client = [System.Net.Sockets.TcpClient]::new('127.0.0.1', __PORT__)
                  try {
                    $writer = [System.IO.StreamWriter]::new($client.GetStream(), [System.Text.Encoding]::UTF8)
                    $writer.AutoFlush = $true
                    $reader = [System.IO.StreamReader]::new($client.GetStream(), [System.Text.Encoding]::UTF8)
                    $argumentList = @()
                    if ($null -ne $arguments) { $argumentList = @($arguments) }
                    $encodedArguments = @($argumentList | ForEach-Object { [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($_)) }) -join ','
                    $writer.WriteLine($command + [char]9 + $encodedArguments)
                    $client.Client.Shutdown([System.Net.Sockets.SocketShutdown]::Send)
                    $reader.ReadToEnd().TrimEnd()
                  } finally { $client.Dispose() }
                }
                __FUNCTIONS__
                $rwxCliParentPid = $PID
                Start-Job -ArgumentList __PORT__, $rwxCliParentPid -ScriptBlock { param($port, $parentPid) while ($true) { try { $client = [System.Net.Sockets.TcpClient]::new('127.0.0.1', $port); $client.Dispose() } catch { Stop-Process -Id $parentPid -Force; break }; Start-Sleep -Seconds 1 } } | Out-Null
                Write-Host 'RWX command terminal ready. Run: rwx-help  (then: rwx-skirmish)'
                """.replace("__PORT__", Integer.toString(port))
                .replace("__FUNCTIONS__", terminalFunctions());
        // 整段脚本 base64 化后约 27 KB：Windows 命令行上限 32 767 字符、cmd.exe 更早就截断，
        // 直接 -EncodedCommand 在真机会静默失败（窗口不出现）。落成临时 .ps1 再用 -File 启动，与长度无关。
        try {
            java.nio.file.Path scriptFile = java.nio.file.Files.createTempFile("rwx-cli-terminal-", ".ps1");
            scriptFile.toFile().deleteOnExit();
            java.nio.file.Files.writeString(scriptFile, script, StandardCharsets.UTF_8);
            new ProcessBuilder(
                    "cmd.exe", "/c", "start", "RWX Command Terminal", "powershell.exe",
                    "-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", scriptFile.toAbsolutePath().toString()
            ).start();
            System.out.println("RWX command terminal opened; enter: rwx-skirmish");
        } catch (IOException error) {
            System.err.println("RWX command terminal could not be opened: " + error.getMessage());
        }
    }

    /**
     * One PowerShell wrapper per registered command, generated from {@link RwxCliCommands} so the
     * terminal can never drift from the command registry.
     */
    private static String terminalFunctions() {
        StringBuilder functions = new StringBuilder();
        for (RwxCliCommands.Command command : RwxCliCommands.Command.values()) {
            if (!com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.allowed(command)) continue;
            if (command.domain() == RwxCliCommands.Domain.PROTOCOL) continue;
            if (functions.length() > 0) functions.append('\n');
            functions.append("function ").append(command.commandName())
                    .append(" { Invoke-RwxCommand '").append(command.commandName()).append("' @args }");
        }
        return functions.toString();
    }
}

