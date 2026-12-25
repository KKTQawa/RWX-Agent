package io.github.rwx.app

import com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxLocalBattleRoomCommands
import com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxLocalBattleRoomCommands.MapEntry as CliMap
import io.github.rwx.session.GameSession
import io.github.rwx.ui.AppNavigator
import io.github.rwx.ui.AppScreen
import io.github.rwx.ui.model.MapEntry
import io.github.rwx.ui.viewmodel.BattleRoomViewModel

internal fun createRwxRoomCommands(
    session: GameSession,
    room: BattleRoomViewModel,
    launch: BattleRoomLaunchCommands,
    gameLaunch: GameLaunchCommands,
    start: GameStartMonitor,
    navigator: AppNavigator,
): RwxLocalBattleRoomCommands {
    val frontend = object : RwxLocalBattleRoomCommands.RoomUi {
        override fun closeRoom() {
            val screen = room.closeRoom()
            if (!navigator.popTo(screen)) navigator.resetTo(screen)
        }

        override fun startBattleRoomGame() = launch.startBattleRoomGame()

        override fun openSkirmish(): CliMap? {
            val map = room.selectCommandSkirmishMap() ?: return null
            room.prepareForMap(map, sandbox = false, returnScreen = AppScreen.MainMenu)
            navigator.push(AppScreen.BattleRoom)
            return map.toCliMap()
        }

        override fun enabledMaps(): List<CliMap> = room.enabledMaps().map(MapEntry::toCliMap)

        override fun selectBattleRoomMap(map: CliMap) {
            room.selectBattleRoomMap(room.enabledMaps().first { it.mapAssetPath == map.mapAssetPath() })
        }

        override fun updateFromNetwork(refresh: Boolean) = room.updateFromNetwork(refresh)
    }
    return RwxLocalBattleRoomCommands(
        session, frontend,
        { room.missionMaps().map(MapEntry::toCliMap) },
        { start.isPending },
        { selected ->
            val map = room.missionMaps().first { it.mapAssetPath == selected.mapAssetPath() }
            room.preselectStandaloneMap(map)
            gameLaunch.enterRwGame(startNew = true)
            start.awaitLoad()
        },
    )
}

private fun MapEntry.toCliMap() = CliMap(mapAssetPath, fileName, displayName, playerCount)
