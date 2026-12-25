import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

Item {
    id: home
    required property var backend
    required property var shell
    readonly property int side: shell.side
    // The selection stays on the last tile reached by the mouse or the focus, as on a console.
    property int pointed: 0
    readonly property bool needsSetup: !backend.isDemo && !backend.canPlay && !backend.canStop && (backend.editable || backend.validating)

    function gameTile() { return tiles.itemAt(0); }
    function selectedTile() { return tiles.itemAt(pointed); }
    function isTile(item) { return item && item.parent === tileList; }
    function primaryItem() {
        return [stopButton, setupButton, playButton].find(item => item.visible && item.enabled) || gameTile();
    }

    Item {
        id: tileRow
        x: home.side; y: 76; width: parent.width - 2 * home.side; height: 104
        Row {
            id: tileList; spacing: 12
            Repeater {
                id: tiles
                model: [{icon: "", name: "Knack II", page: 0, tab: 0},
                        {icon: "settings", name: qsTr("Configurações"), page: 1, tab: 0},
                        {icon: "gamepad", name: qsTr("Controles"), page: 1, tab: 2},
                        {icon: "folder", name: qsTr("Instalação"), page: 3, tab: 0},
                        {icon: "logs", name: qsTr("Logs e diagnóstico"), page: 2, tab: 0}]
                delegate: Button {
                    id: tile
                    required property int index
                    required property var modelData
                    readonly property bool grown: home.pointed === index
                    objectName: ["gameTile", "navPage1", "navControllers", "navPage3", "navPage2"][index]
                    text: modelData.name
                    Accessible.name: text
                    y: grown ? 0 : 7
                    width: grown ? 104 : 68; height: width
                    Behavior on width { enabled: home.shell.motionAllowed; NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
                    onHoveredChanged: {
                        if (!hovered) return;
                        home.pointed = index;
                        // Enter must open the highlighted tile, not the one the keyboard left behind.
                        if (home.isTile(home.shell.activeFocusItem)) forceActiveFocus();
                    }
                    onActiveFocusChanged: if (activeFocus) home.pointed = index
                    onClicked: {
                        home.shell.sound("select");
                        if (modelData.page) home.shell.openSettings(modelData.page, modelData.tab);
                        else home.shell.focusItem(home.primaryItem());
                    }
                    contentItem: Item {
                        KnackIcon { visible: tile.index > 0; anchors.centerIn: parent; width: tile.grown ? 42 : 30; height: width; symbol: tile.modelData.icon || "relic"; ink: "white" }
                    }
                    background: Item {
                        Rectangle { anchors.fill: parent; radius: 20; color: "transparent"; border.width: 3; border.color: "white"; visible: tile.grown }
                        Rectangle { anchors.fill: parent; anchors.margins: tile.grown ? 7 : 0; radius: 14; color: "#e6232b3d" }
                        Item {
                            id: face; anchors.fill: parent; anchors.margins: tile.grown ? 7 : 0
                            visible: false; layer.enabled: tile.index === 0; clip: true
                            Image {
                                source: tile.index === 0 ? Qt.resolvedUrl("art/knack-keyart.jpg") : ""
                                asynchronous: true; mipmap: true; sourceSize.width: 1280
                                width: face.width * 5.2; height: width * 9 / 16; x: -width * 0.525; y: -height * 0.2
                            }
                        }
                        Rectangle { id: faceMask; anchors.fill: face; radius: 14; visible: false; layer.enabled: tile.index === 0 }
                        MultiEffect { visible: tile.index === 0; anchors.fill: face; source: face; maskEnabled: true; maskSource: faceMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
                    }
                }
            }
        }
        Label {
            // Each unselected tile takes 80 px, so the name sits beside the selected one.
            x: home.pointed * 80 + 118; y: 78
            text: tiles.model[home.pointed].name; font.pixelSize: 18; style: Text.Raised; styleColor: "#800a0d15"
        }
    }

    ColumnLayout {
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.leftMargin: home.side; anchors.rightMargin: home.side; anchors.bottomMargin: 14
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.bottomMargin: 32; spacing: 16
            ActionButton {
                id: playButton; objectName: "playButton"
                visible: !home.needsSetup && !stopButton.visible
                Layout.preferredWidth: Math.max(260, implicitWidth); implicitHeight: 58; font.pixelSize: 19
                text: backend.isDemo ? qsTr("Jogar · simulação") : qsTr("Jogar")
                primary: true; enabled: backend.canPlay; onClicked: { home.shell.sound("launch"); backend.play(); }
            }
            ActionButton {
                id: setupButton; objectName: "setupButton"; visible: home.needsSetup
                Layout.preferredWidth: Math.max(260, implicitWidth); implicitHeight: 58; font.pixelSize: 19
                text: backend.validating ? qsTr("Validando…") : backend.gameDir ? qsTr("Validar") : qsTr("Escolher pasta")
                primary: true; enabled: backend.editable
                onClicked: backend.gameDir ? backend.validateFolder() : home.shell.chooseFolder()
            }
            ActionButton {
                id: stopButton; objectName: "stopButton"; visible: backend.canStop
                Layout.preferredWidth: Math.max(260, implicitWidth); implicitHeight: 58; font.pixelSize: 19
                text: backend.isDemo ? qsTr("Encerrar simulação") : qsTr("Encerrar sessão")
                danger: true; enabled: backend.canStop; onClicked: backend.stop()
            }
            ActionButton {
                id: moreButton; objectName: "moreButton"
                implicitWidth: 58; implicitHeight: 58; glyph: "more"
                Accessible.name: qsTr("Mais opções")
                onClicked: moreMenu.open()
                KnackMenu {
                    id: moreMenu; objectName: "moreMenu"; y: -height - 10
                    KnackMenuItem { text: qsTr("Escolher pasta"); enabled: backend.editable; onTriggered: home.shell.chooseFolder() }
                    KnackMenuItem { text: qsTr("Validar"); enabled: backend.editable; onTriggered: backend.validateFolder() }
                    KnackMenuItem { text: home.shell.gameplayArt ? qsTr("Arte original") : qsTr("Captura do port"); onTriggered: home.shell.gameplayArt = !home.shell.gameplayArt }
                }
            }
            Label {
                objectName: "homeStatus"
                Layout.fillWidth: true; Layout.leftMargin: 8
                text: !backend.canStop && backend.validationState === "unverified" ? qsTr("Compatibilidade não verificada")
                    : !backend.canStop && backend.validationState === "valid" ? "" : backend.stateLabel
                color: backend.state === "FAILED" ? "#ffb4ab" : "#d8ffffff"; font.pixelSize: 15; wrapMode: Text.WordWrap
                style: Text.Raised; styleColor: "#800a0d15"
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 14; uniformCellSizes: true
            InfoCard {
                objectName: "homePlayers"; glyph: "players"; caption: qsTr("Jogadores locais")
                text: !backend.isDemo && backend.players === 2 ? qsTr("Cooperativo") : qsTr("Solo")
                enabled: !backend.isDemo && backend.editable
                onClicked: backend.setPlayers(3 - backend.players)
            }
            InfoCard {
                glyph: "monitor"; caption: qsTr("Modo de janela")
                text: [qsTr("Janela"), qsTr("Sem bordas"), qsTr("Tela cheia")][["windowed", "borderless", "fullscreen"].indexOf(backend.settings.display_mode)]
                    + (backend.settings.display_mode === "windowed" && backend.settings.window_resolution !== "auto" ? " · " + backend.settings.window_resolution : "")
                onClicked: home.shell.openSettings(1, 1)
            }
            InfoCard {
                glyph: "language"; caption: qsTr("Idioma do jogo")
                text: backend.languageIndex >= 0 ? backend.languageOptions[backend.languageIndex].label : "—"
                onClicked: home.shell.openSettings(1, 0)
            }
            InfoCard {
                glyph: "check"
                caption: backend.validationState === "valid" ? qsTr("Instalação válida") : qsTr("Instalação")
                text: backend.installationId ? backend.installationId + " · " + backend.installationVersion
                    : backend.gameDir ? backend.gameDir : qsTr("Nenhuma pasta selecionada.")
                onClicked: home.shell.openSettings(3, 0)
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.topMargin: 14; spacing: 12
            Label {
                text: qsTr("Projeto comunitário não oficial") + " · Knack II © Sony Interactive Entertainment"
                font.pixelSize: 11; color: "#a8ffffff"; elide: Text.ElideRight; Layout.fillWidth: true
            }
            Label { objectName: "launcherVersionLabel"; text: launcherVersion === "dev" ? "dev" : "V" + launcherVersion; font.pixelSize: 11; color: "#a8ffffff" }
        }
    }
}
