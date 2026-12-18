package com.corrodinggames.rts.game.ai.custom.rwx_cli_tool;

import java.util.ArrayList;
import java.util.List;

/**
 * Splits the plain-text command form into argv.
 *
 * <p>The canonical transport is a tab followed by base64 values, which is lossless and needs no
 * quoting. Hand-typed lines and simpler clients still send whitespace-separated text, so this
 * splitter implements the quoting the manual already promised: double or single quotes group a
 * value with spaces ({@code --name "Lake (2p)"}), and a backslash escapes the next character.
 * Quotes are removed, so the server sees the value exactly as typed.</p>
 *
 * <p>This is deliberately a small POSIX-like splitter, not a shell: no variable expansion, no
 * globbing, no command substitution.</p>
 *
 * <p>{@link #segments} layers command chaining on top of the same quoting rules. It is separate
 * from {@link #split} because chaining is decided before any command is parsed: one line may be
 * several commands, and each keeps its own raw text so quotes survive until its own invocation.</p>
 */
public final class RwxCommandLine {
    private RwxCommandLine() { }

    /** How the segment before this one releases it. */
    public enum Operator {
        /** The first segment of a chain. */
        NONE,
        /** {@code &&}: run only when nothing before it failed. */
        AND,
        /** {@code &&&}: same gating as {@code &&}, after the simulation has stepped once. */
        SETTLE
    }

    /** One command of a chain; {@link #text} still carries its own quotes. */
    public static final class Segment {
        public final String text;
        public final Operator operator;
        /** Only meaningful for {@link Operator#SETTLE}. */
        public final int settleMillis;

        Segment(String text, Operator operator, int settleMillis) {
            this.text = text;
            this.operator = operator;
            this.settleMillis = settleMillis;
        }
    }

    /**
     * Upper bound for one {@code &&&} wait, used when the operator carries no explicit duration.
     *
     * <p>A running match steps within a frame, so the wait normally ends in single-digit
     * milliseconds. The cap only decides how long to keep waiting while nothing is simulating —
     * the menu, or a map still loading — where no honest signal exists.</p>
     */
    public static final int DEFAULT_SETTLE_MILLIS = 1000;

    /** Longest accepted {@code &&&<millis>}; keeps a typo from hanging a client for minutes. */
    public static final int MAX_SETTLE_MILLIS = 60_000;

    /** Returns one token per argument; throws on an unterminated quote. */
    public static List<String> split(String line) {
        List<String> tokens = new ArrayList<>();
        if (line == null) return tokens;
        StringBuilder current = new StringBuilder();
        boolean inSingle = false;
        boolean inDouble = false;
        boolean escaped = false;
        boolean hasToken = false;
        for (int index = 0; index < line.length(); index++) {
            char ch = line.charAt(index);
            if (escaped) {
                current.append(ch);
                hasToken = true;
                escaped = false;
                continue;
            }
            if (ch == '\\' && !inSingle) {
                escaped = true;
                hasToken = true;
                continue;
            }
            if (ch == '\'' && !inDouble) {
                inSingle = !inSingle;
                hasToken = true;
                continue;
            }
            if (ch == '"' && !inSingle) {
                inDouble = !inDouble;
                hasToken = true;
                continue;
            }
            if (!inSingle && !inDouble && Character.isWhitespace(ch)) {
                if (hasToken) {
                    tokens.add(current.toString());
                    current.setLength(0);
                    hasToken = false;
                }
                continue;
            }
            current.append(ch);
            hasToken = true;
        }
        if (escaped) {
            // A trailing backslash is a literal backslash, not an unfinished escape.
            current.append('\\');
        }
        if (inSingle || inDouble) {
            throw new IllegalArgumentException("unterminated quote in command line");
        }
        if (hasToken) tokens.add(current.toString());
        return tokens;
    }

    /**
     * Splits one line into a chain of commands.
     *
     * <p>Operators are recognised only outside quotes, so {@code --name "a && b"} stays a single
     * value. Recognised forms:</p>
     *
     * <ul>
     *   <li>{@code A && B} — run B only when A did not answer {@code error:}.</li>
     *   <li>{@code A &&& B} — as {@code &&}, after the simulation has stepped once or
     *       {@link #DEFAULT_SETTLE_MILLIS} elapsed.</li>
     *   <li>{@code A &&&1500 B} — same, with an explicit wait cap in milliseconds.</li>
     *   <li>{@code # …} — a comment, from {@code #} to the end of the line. Following POSIX, it
     *       only starts a comment at a word start, so {@code chat hello#world} keeps its text.</li>
     * </ul>
     *
     * <p>Returns a single segment for an ordinary line, so callers may always take this route.</p>
     */
    public static List<Segment> segments(String line) {
        List<Segment> result = new ArrayList<>();
        if (line == null) return result;
        StringBuilder current = new StringBuilder();
        boolean inSingle = false;
        boolean inDouble = false;
        boolean escaped = false;
        Operator pending = Operator.NONE;
        int pendingSettle = DEFAULT_SETTLE_MILLIS;
        for (int index = 0; index < line.length(); index++) {
            char ch = line.charAt(index);
            if (escaped) {
                current.append(ch);
                escaped = false;
                continue;
            }
            if (ch == '\\' && !inSingle) {
                current.append(ch);
                escaped = true;
                continue;
            }
            if (ch == '\'' && !inDouble) {
                inSingle = !inSingle;
                current.append(ch);
                continue;
            }
            if (ch == '"' && !inSingle) {
                inDouble = !inDouble;
                current.append(ch);
                continue;
            }
            if (inSingle || inDouble) {
                current.append(ch);
                continue;
            }
            if (ch == '#') {
                boolean wordStart = current.length() == 0
                        || Character.isWhitespace(current.charAt(current.length() - 1));
                if (wordStart) break;
                current.append(ch);
                continue;
            }
            if (ch == '&' && index + 1 < line.length() && line.charAt(index + 1) == '&') {
                int next = index + 2;
                Operator operator = Operator.AND;
                int settleMillis = DEFAULT_SETTLE_MILLIS;
                if (next < line.length() && line.charAt(next) == '&') {
                    operator = Operator.SETTLE;
                    next++;
                    int digits = next;
                    while (next < line.length() && Character.isDigit(line.charAt(next))) next++;
                    if (next > digits) settleMillis = settleMillis(line.substring(digits, next));
                }
                result.add(new Segment(requireText(current), pending, pendingSettle));
                current.setLength(0);
                pending = operator;
                pendingSettle = settleMillis;
                index = next - 1;
                continue;
            }
            current.append(ch);
        }
        if (inSingle || inDouble) {
            throw new IllegalArgumentException("unterminated quote in command line");
        }
        String tail = current.toString().trim();
        if (!tail.isEmpty()) {
            result.add(new Segment(tail, pending, pendingSettle));
        } else if (pending != Operator.NONE) {
            throw new IllegalArgumentException("chain ends with a dangling operator");
        }
        return result;
    }

    private static String requireText(StringBuilder current) {
        String text = current.toString().trim();
        if (text.isEmpty()) {
            throw new IllegalArgumentException("chain has an empty command between operators");
        }
        return text;
    }

    private static int settleMillis(String digits) {
        int millis;
        try {
            millis = Integer.parseInt(digits);
        } catch (NumberFormatException tooLarge) {
            return MAX_SETTLE_MILLIS;
        }
        if (millis < 1) return 1;
        return Math.min(millis, MAX_SETTLE_MILLIS);
    }
}
