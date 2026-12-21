package io.github.rwx.cua

import io.github.rwx.SwingAppHost
import io.github.rwx.app.AppOptions
import io.github.rwx.app.MicroJson
import io.github.rwx.slick.SlickCanvasHost
import java.awt.Dimension
import java.awt.GraphicsEnvironment
import java.nio.file.Files
import java.nio.file.Path
import javax.swing.SwingUtilities

/**
 * `--cua=<json>`：把客户端钉在固定的客户区尺寸（可选位置）上。
 *
 * 这是“窗口几何”这一件事，和 `rwx-battleroom-start --cua` 的对局模式是两件事：评测要用固定
 * 尺寸的截图空间，而是否进入键鼠模式由开局命令决定。
 *
 * 配置文件：
 * `<pre>{"window": {"width": 1280, "height": 960, "x": 0, "y": 0}, "title": "RWX-…"}</pre>`
 * 不给 `x`/`y` 时把**客户区**摆在工作区正中央（窗口装饰由这里换算掉，不是把窗口居中）。
 */
object CuaWindow {
    private data class Spec(val width: Int, val height: Int, val x: Int?, val y: Int?)

    /** 建窗之前要用的客户区尺寸；`pack()` 会自己把窗口装饰加上去。 */
    fun preferredSize(configPath: String): Dimension? {
        val spec = runCatching { read(Path.of(configPath)) }.getOrNull() ?: return null
        return Dimension(spec.width, spec.height)
    }

    fun install(options: AppOptions, host: SwingAppHost): AutoCloseable {
        val path = Path.of(requireNotNull(options.cuaConfig) { "--cua needs a config file" })
        val spec = read(path)
        // Gameplay consumes key events as controls. Keep IME composition on the menu's text fields.
        host.gameCanvas.enableInputMethods(false)
        pin(host, spec)
        return AutoCloseable { }
    }

    private fun read(path: Path): Spec {
        require(Files.isRegularFile(path)) { "CUA window config not found: $path" }
        val window = MicroJson.read(path)["window"] as? Map<*, *>
            ?: error("CUA window config needs \"window\": {\"width\": …, \"height\": …}")
        val width = int(window, "width") ?: error("CUA window config needs window.width")
        val height = int(window, "height") ?: error("CUA window config needs window.height")
        require(width > 0 && height > 0) { "CUA window size must be positive: ${width}x$height" }
        return Spec(width, height, int(window, "x"), int(window, "y"))
    }

    /**
     * 客户区应当已经是目标尺寸（`SwingAppHost` 用 preferredSize + `pack()` 摆好了），这里只做收尾：
     * 摆位置（给定 x/y 就钉住，否则居中）并锁死尺寸。真的对不上才退回到按差值改几次。
     *
     * 启动器用 `-Dsun.java2d.uiScale=1` 跑，所以这里的单位和客户区像素一一对应。
     */
    private fun pin(host: SwingAppHost, spec: Spec) {
        Thread({
            var seen = "none"
            for (attempt in 1..60) {
                Thread.sleep(150)
                var matched = false
                SwingUtilities.invokeAndWait {
                    val canvas = SlickCanvasHost.gameCanvasSize()
                    if (canvas == null || canvas.width <= 0 || canvas.height <= 0) {
                        seen = "canvas=${canvas?.width}x${canvas?.height}"
                        return@invokeAndWait
                    }
                    seen = "${canvas.width}x${canvas.height}"
                    matched = canvas.width == spec.width && canvas.height == spec.height
                    if (matched) {
                        if (spec.x != null && spec.y != null) host.frame.setLocation(spec.x, spec.y) else center(host)
                    } else {
                        // 兜底：按“当前窗口 + 缺口”收敛，窗口装饰不会被重复加减。
                        val frameSize = host.frame.size
                        host.frame.setSize(
                            frameSize.width + (spec.width - canvas.width),
                            frameSize.height + (spec.height - canvas.height),
                        )
                    }
                }
                if (matched) {
                    SwingUtilities.invokeLater { host.frame.isResizable = false }
                    val where = if (spec.x != null && spec.y != null) "${spec.x},${spec.y}" else "center"
                    println("RWX_CUA_WINDOW pinned ${spec.width}x${spec.height} at $where")
                    return@Thread
                }
                if (attempt % 10 == 0) println("RWX_CUA_WINDOW waiting ${seen} -> ${spec.width}x${spec.height}")
            }
            println("RWX_CUA_WINDOW did not settle at ${spec.width}x${spec.height} (last canvas $seen)")
        }, "RWX-cua-window").apply { isDaemon = true }.start()
    }

    /** 让客户区（不是窗口）落在工作区正中央：窗口位置 = 居中位置 - 左上装饰。 */
    private fun center(host: SwingAppHost) {
        val canvas = SlickCanvasHost.gameCanvasSize() ?: return
        val work = GraphicsEnvironment.getLocalGraphicsEnvironment().maximumWindowBounds
        val insets = host.frame.insets
        host.frame.setLocation(
            work.x + (work.width - canvas.width) / 2 - insets.left,
            work.y + (work.height - canvas.height) / 2 - insets.top,
        )
    }

    private fun int(json: Map<*, *>, key: String): Int? = when (val value = json[key]) {
        null -> null
        is Number -> value.toInt()
        else -> value.toString().trim().toIntOrNull()
    }
}
