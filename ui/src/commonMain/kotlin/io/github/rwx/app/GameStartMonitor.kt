package io.github.rwx.app

import io.github.rwx.i18n.I18n
import io.github.rwx.logger
import io.github.rwx.session.GameSession
import io.github.rwx.ui.AppScreen
import io.github.rwx.ui.AppNavigator
import io.github.rwx.ui.model.Dialog
import io.github.rwx.ui.model.DialogButton
import io.github.rwx.ui.viewmodel.DialogViewModel
import java.util.concurrent.CompletableFuture

internal class GameStartMonitor(
    private val gameSession: GameSession,
    private val dialogViewModel: DialogViewModel,
    private val refreshMainMenu: () -> Unit,
    private val navigator: () -> AppNavigator,
) {
    private var mapPath: String? = null
    private var failureReturnScreen: AppScreen? = null
    private var completion: CompletableFuture<Unit>? = null

    val isPending: Boolean
        get() = mapPath != null

    fun currentMapPath(): String? = mapPath

    fun set(mapPath: String, failureReturnScreen: AppScreen) {
        clear()
        this.mapPath = mapPath
        this.failureReturnScreen = failureReturnScreen
    }

    fun awaitLoad(): CompletableFuture<Unit> {
        check(isPending) { "No map launch is pending" }
        return CompletableFuture<Unit>().also { completion = it }
    }

    fun clear() {
        val pending = completion
        completion = null
        mapPath = null
        failureReturnScreen = null
        pending?.completeExceptionally(IllegalStateException("Map launch was cancelled"))
    }

    fun drive() {
        val pendingMapPath = mapPath ?: return
        val loadError = gameSession.mapLoadError(pendingMapPath)
        if (loadError != null) {
            val returnScreen = failureReturnScreen ?: AppScreen.MainMenu
            completion?.completeExceptionally(loadError)
            clear()
            logger.error(loadError) { "Unable to enter RW game for map: $pendingMapPath" }
            dialogViewModel.show(
                Dialog(
                    title = I18n.mapload.title(),
                    message = I18n.mapload.message(),
                    buttons = listOf(DialogButton(I18n.common.ok())),
                ),
            )
            if (returnScreen == AppScreen.MainMenu) {
                refreshMainMenu()
            }
            if (!navigator().popTo(returnScreen)) navigator().resetTo(returnScreen)
            return
        }
        if (gameSession.isMapLoaded(pendingMapPath)) {
            val loaded = completion
            completion = null
            clear()
            loaded?.complete(Unit)
        }
    }
}
