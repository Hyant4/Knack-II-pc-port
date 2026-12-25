import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ApplicationWindow {
    id: window
    required property var backend
    property int page: 0
    property int settingsTab: 0
    property bool gpuAdvanced: false
    readonly property string gpuPresetLabel: {
        for (const profile of backend.gpuPresets) {
            if (profile.id === backend.gpuPresetId) return profile.label;
        }
        return qsTr("Personalizado");
    }
    property bool gameplayArt: false
    property bool motionAllowed: typeof launcherMotionAllowed === "undefined" ? false : launcherMotionAllowed
    readonly property int side: width < 1150 ? 28 : 60
    // Labels of the confirm and back buttons on the connected controller; empty without one.
    property var padButtons: []
    property Item hoveredRow: null
    readonly property string description: {
        const row = hoveredRow || activeFocusItem;
        return row && row.hint !== undefined ? row.hint : "";
    }
    readonly property var dialogs: [errorsDialog, baseConfirm, updateConfirm, restoreConfirm, launcherUpdateDialog]
    width: 1280; height: 720; minimumWidth: 980; minimumHeight: 640
    visible: true
    title: backend.isDemo ? qsTr("Knack II PC — Demonstração") : "Knack II PC"
    color: "#0b0e17"; font.family: "Segoe UI"; font.pixelSize: 14
    palette.window: "#1d2538"; palette.windowText: "white"
    palette.text: "white"; palette.base: "#141a2a"
    palette.button: "#2a3349"; palette.buttonText: "white"
    palette.highlight: "white"; palette.highlightedText: "#0b0e17"
    palette.mid: "#3b4663"; palette.placeholderText: "#8effffff"
    onClosing: function(event) { event.accepted = backend.requestClose(); }
    Connections { target: backend; ignoreUnknownSignals: true; function onCloseReady() { window.close(); } }

    signal soundRequested(string name)
    // One action may ask for several sounds; the most specific one plays.
    readonly property var soundOrder: ["select", "move", "back", "error", "launch"]
    property int nextSound: -1
    property bool openingByFocus: false  // Not a choice, so it makes no sound of its own.
    function sound(name) {
        if (openingByFocus) return;
        nextSound = Math.max(nextSound, soundOrder.indexOf(name));
        Qt.callLater(playSound);
    }
    function playSound() {
        if (nextSound >= 0) soundRequested(soundOrder[nextSound]);
        nextSound = -1;
    }
    readonly property string errorNotice: backend.notificationError ? backend.notification : ""
    onErrorNoticeChanged: if (errorNotice.length) sound("error")

    onPageChanged: {
        if (page === 0) sound("back");
        if (motionAllowed) pageFade.restart();
        Qt.callLater(settleFocus);
    }
    onSettingsTabChanged: Qt.callLater(settleFocus)
    NumberAnimation { id: pageFade; target: content; property: "opacity"; from: 0; to: 1; duration: 220; easing.type: Easing.OutCubic }
    readonly property bool playable: backend.canPlay
    readonly property bool playing: backend.canStop
    onPlayableChanged: Qt.callLater(settleFocus)
    onPlayingChanged: Qt.callLater(settleFocus)
    Component.onCompleted: Qt.callLater(settleFocus)

    function openSettings(target, tab) { settingsTab = tab; page = target; }
    function openCategory(index) {
        if (index < 3) settingsTab = index;
        page = index < 3 ? 1 : index === 3 ? 3 : 2;
    }
    function chooseFolder() { folderDialog.open(); }
    function chooseBasePackage() { baseFileDialog.open(); }
    function chooseUpdatePackage() { updateFileDialog.open(); }
    function confirmRestore() { restoreConfirm.open(); }
    function showErrors() { errorsDialog.open(); }

    // Keyboard and controller navigation. Controls reach this through navigate().
    function focusItem(item) {
        if (!item) return false;
        item.forceActiveFocus(Qt.TabFocusReason);
        reveal(item);
        if (item.selectOnFocus) {
            openingByFocus = true;
            item.click();
            openingByFocus = false;
        }
        return true;
    }
    function settleFocus() {
        if (dialogs.some(dialog => dialog.visible)) return;
        const item = activeFocusItem;
        const inSettings = isInside(item, settingsPage);
        if (page === 0) {
            const primary = home.primaryItem();
            if (!isInside(item, home) || !item.visible || !item.enabled || item.objectName === "gameTile" || item.primary) focusItem(primary);
        } else if (!inSettings || item.selectOnFocus && !item.current) {
            focusItem(settingsPage.categoryItem());
        }
    }
    function isInside(item, ancestor) {
        while (item && item !== ancestor) item = item.parent;
        return !!item;
    }
    function reveal(item) {
        let flick = item.parent;
        while (flick && (flick.contentY === undefined || flick.contentHeight === undefined)) flick = flick.parent;
        if (!flick) return;
        const top = item.mapToItem(flick.contentItem, 0, 0).y;
        if (top < flick.contentY + 12) flick.contentY = Math.max(0, top - 60);
        else if (top + item.height > flick.contentY + flick.height - 12)
            flick.contentY = Math.max(0, Math.min(top + item.height + 60, flick.contentHeight) - flick.height);
    }
    function focusable(item, found) {
        if (!item.visible || !item.enabled) return found;
        if (item.activeFocusOnTab && !item.readOnly) found.push(item);
        for (const child of item.children) focusable(child, found);
        return found;
    }
    function nearest(scope, from, dx, dy) {
        const box = item => {
            const point = item.mapToItem(null, 0, 0);
            return {left: point.x, top: point.y, right: point.x + item.width, bottom: point.y + item.height};
        };
        const a = box(from);
        let best = null, bestScore = Infinity;
        for (const item of focusable(scope, [])) {
            if (item === from) continue;
            const b = box(item);
            const along = dx ? (dx > 0 ? b.left - a.right : a.left - b.right) : dy > 0 ? b.top - a.bottom : a.top - b.bottom;
            const gap = dx ? Math.max(0, b.top - a.bottom, a.top - b.bottom) : Math.max(0, b.left - a.right, a.left - b.right);
            if (along < -8 || dx && gap > 40) continue;
            const score = along + 2 * gap + 0.1 * Math.abs(dx ? b.top - a.top : b.left - a.left);
            if (score < bestScore) { best = item; bestScore = score; }
        }
        return best;
    }
    function moveFocus(dx, dy) {
        const from = activeFocusItem;
        const dialog = dialogs.find(entry => entry.visible);
        if (dialog) return focusItem(nearest(dialog.contentItem.parent, from, dx, dy));
        if (page === 0) {
            const next = nearest(shell, from, dx, dy);
            // Coming back up lands on the tile that is still highlighted.
            return focusItem(dy < 0 && home.isTile(next) && !home.isTile(from) ? home.selectedTile() : next);
        }
        const inPanel = isInside(from, settingsPage.panel);
        const scope = inPanel ? settingsPage.panel : isInside(from, settingsPage.sidebar) ? settingsPage.sidebar : shell;
        if (focusItem(nearest(scope, from, dx, dy))) return true;
        if (inPanel && dx < 0) return focusItem(settingsPage.categoryItem());
        if (!inPanel && dx > 0) return focusItem(focusable(settingsPage.panel, [])[0]);
        const flick = settingsPage.scroller;
        if (inPanel && dy && flick) {
            const y = Math.max(0, Math.min(flick.contentY + dy * 160, flick.contentHeight - flick.height));
            if (y !== flick.contentY) { flick.contentY = y; return true; }
        }
        return focusItem(nearest(shell, from, dx, dy));
    }
    function back() {
        if (backend.notificationError && backend.notification.length) backend.dismissNotification();
        else if (page !== 0) page = 0;
        else return false;
        return true;
    }
    function navigate(event) {
        const item = activeFocusItem;
        if (!item) return;
        const step = {[Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1]}[event.key];
        if (step && item.popup && item.popup.visible) sound("move");
        else if (event.key === Qt.Key_Escape && (item.popup && item.popup.visible || dialogs.some(dialog => dialog.visible))) sound("back");
        else if (item.popup && item.popup.visible) return;
        else if (step) {
            const moved = moveFocus(step[0], step[1]);
            if (moved) sound("move");
            event.accepted = moved || !!item.popup;
        }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (event.isAutoRepeat) event.accepted = true;
            else if (typeof item.click === "function") { item.click(); event.accepted = true; }
        } else if (event.key === Qt.Key_Escape) event.accepted = back();
    }

    component Hint: Label { color: "#b8ffffff"; wrapMode: Text.WordWrap; textFormat: Text.PlainText; lineHeight: 1.2; Layout.fillWidth: true; font.pixelSize: 13 }
    component PanelDialog: Dialog {
        id: panelDialog
        modal: true; focus: true; anchors.centerIn: Overlay.overlay; padding: 24; topPadding: 12
        header: Label { text: panelDialog.title; font.pixelSize: 22; font.weight: Font.Light; wrapMode: Text.WordWrap; padding: 24; bottomPadding: 8 }
        background: Rectangle { color: "#1d2538"; radius: 18; border.color: "#3b4663" }
        Overlay.modal: Rectangle { color: "#a6060810" }
        onOpened: window.focusItem(window.focusable(footer, []).slice(-1)[0])
        onClosed: Qt.callLater(window.settleFocus)
    }
    component DialogButtons: Item {
        default property alias buttons: buttonRow.data
        implicitHeight: 82; implicitWidth: buttonRow.implicitWidth + 48
        RowLayout { id: buttonRow; anchors.right: parent.right; anchors.rightMargin: 24; y: 12; spacing: 16 }
    }
    component ConfirmButtons: DialogButtons {
        required property var dialog
        ActionButton { text: qsTr("Confirmar"); onClicked: dialog.accept() }
        ActionButton { text: qsTr("Cancelar"); onClicked: dialog.reject() }
    }
    FolderDialog {
        id: folderDialog; objectName: "folderDialog"
        title: qsTr("Selecione a pasta do Knack II")
        acceptLabel: qsTr("Escolher pasta")
        rejectLabel: qsTr("Cancelar")
        onAccepted: backend.selectFolder(selectedFolder.toString())
    }
    PanelDialog {
        id: errorsDialog; objectName: "errorsDialog"; title: qsTr("Erros registrados")
        width: Math.min(window.width - 80, 720); height: 350
        footer: DialogButtons { ActionButton { text: qsTr("Fechar"); onClicked: errorsDialog.close() } }
        contentItem: ScrollView { TextArea { text: backend.errorText; textFormat: TextEdit.PlainText; readOnly: true; wrapMode: TextEdit.WrapAnywhere; selectByMouse: true } }
    }
    FileDialog {
        id: baseFileDialog; objectName: "baseFileDialog"
        title: qsTr("Selecione o PKG do jogo-base")
        acceptLabel: qsTr("Abrir")
        rejectLabel: qsTr("Cancelar")
        nameFilters: ["PlayStation 4 (*.pkg)"]
        onAccepted: if (backend.updateManager) backend.updateManager.inspectBase(selectedFile.toString())
    }
    PanelDialog {
        id: baseConfirm; objectName: "baseConfirm"
        title: qsTr("Extrair jogo na pasta do PKG?")
        width: Math.min(window.width - 80, 640)
        footer: ConfirmButtons { dialog: baseConfirm }
        contentItem: Label { text: backend.updateManager ? backend.updateManager.preview : ""; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
        onAccepted: if (backend.updateManager) backend.updateManager.extractBase()
    }
    FileDialog {
        id: updateFileDialog; objectName: "updateFileDialog"
        title: qsTr("Selecione o PKG de atualização")
        acceptLabel: qsTr("Abrir")
        rejectLabel: qsTr("Cancelar")
        nameFilters: ["PlayStation 4 (*.pkg)"]
        onAccepted: if (backend.updateManager) backend.updateManager.inspect(selectedFile.toString())
    }
    PanelDialog {
        id: updateConfirm; objectName: "updateConfirm"
        title: qsTr("Instalar atualização do jogo?")
        width: Math.min(window.width - 80, 640)
        footer: ConfirmButtons { dialog: updateConfirm }
        contentItem: Label { text: backend.updateManager ? backend.updateManager.preview : ""; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        onAccepted: if (backend.updateManager) backend.updateManager.install()
    }
    PanelDialog {
        id: restoreConfirm; objectName: "restoreConfirm"
        title: qsTr("Restaurar arquivos anteriores?")
        width: Math.min(window.width - 80, 640)
        footer: ConfirmButtons { dialog: restoreConfirm }
        contentItem: Label { text: qsTr("A atualização será desfeita usando o backup. Arquivos alterados depois da atualização bloqueiam a restauração para preservar suas mudanças."); wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        onAccepted: if (backend.updateManager) backend.updateManager.restore()
    }
    PanelDialog {
        id: launcherUpdateDialog; objectName: "launcherUpdateDialog"
        readonly property var updater: backend.launcherUpdate
        readonly property bool working: updater ? updater.busy : false
        title: qsTr("Atualizar launcher")
        width: Math.min(window.width - 80, 560)
        closePolicy: working ? Popup.NoAutoClose : Popup.CloseOnEscape
        contentItem: ColumnLayout {
            spacing: 12
            Label {
                text: updaterVersion.length ? "V" + launcherVersion + "  →  V" + updaterVersion : ""
                readonly property string updaterVersion: launcherUpdateDialog.updater ? launcherUpdateDialog.updater.availableVersion : ""
                visible: text.length > 0; font.pixelSize: 18; font.weight: Font.DemiBold
            }
            Hint { text: qsTr("Tamanho do download: ") + (launcherUpdateDialog.updater ? launcherUpdateDialog.updater.downloadSize : ""); visible: !launcherUpdateDialog.working }
            Hint { text: qsTr("O launcher baixa a versão nova do GitHub, confere os arquivos e reabre sozinho. Saves, configurações e a pasta do jogo não mudam.") }
            Hint { text: qsTr("Encerre o jogo antes de atualizar."); visible: !launcherUpdateDialog.working && !backend.editable; color: "#ffd58a" }
            Label {
                objectName: "launcherUpdateProgress"
                text: launcherUpdateDialog.updater ? launcherUpdateDialog.updater.status : ""
                visible: text.length > 0; wrapMode: Text.WordWrap; textFormat: Text.PlainText; Layout.fillWidth: true
                color: launcherUpdateDialog.updater && launcherUpdateDialog.updater.failed ? "#ffb4ab" : "white"
            }
        }
        footer: DialogButtons {
            ActionButton { text: qsTr("Ver novidades"); onClicked: launcherUpdateDialog.updater.openNotes() }
            ActionButton {
                objectName: "launcherUpdateCancel"; text: qsTr("Cancelar")
                onClicked: launcherUpdateDialog.working ? launcherUpdateDialog.updater.cancel() : launcherUpdateDialog.close()
            }
            ActionButton {
                objectName: "launcherUpdateConfirm"
                text: qsTr("Atualizar agora"); primary: true
                enabled: backend.editable && launcherUpdateDialog.updater && launcherUpdateDialog.updater.availableVersion.length > 0
                onClicked: launcherUpdateDialog.updater.install()
            }
        }
    }
    Connections {
        target: backend.updateManager
        function onPreviewReady() { updateConfirm.open(); }
        function onBasePreviewReady() { baseConfirm.open(); }
    }

    FocusScope {
        id: shell
        anchors.fill: parent; focus: true
        Keys.onPressed: event => window.navigate(event)

        Item {
            objectName: "knackHero"; anchors.fill: parent; clip: true
            opacity: window.page === 0 ? 1 : 0; visible: opacity > 0
            Behavior on opacity { enabled: window.motionAllowed; NumberAnimation { duration: 260 } }
            Image {
                anchors.fill: parent; source: Qt.resolvedUrl(window.gameplayArt ? "art/knack-gameplay.png" : "art/knack-keyart.jpg")
                fillMode: Image.PreserveAspectCrop; horizontalAlignment: Image.AlignLeft; asynchronous: true; mipmap: true
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0; color: "#e60a0d15" } GradientStop { position: 0.3; color: "#590a0d15" }
                    GradientStop { position: 0.55; color: "#260a0d15" } GradientStop { position: 0.8; color: "#cc0a0d15" }
                    GradientStop { position: 1; color: "#f70a0d15" }
                }
            }
        }
        Rectangle {
            anchors.fill: parent; z: -1
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#131a2b" } GradientStop { position: 1; color: "#0b0e17" } }
        }

        Item {
            id: content
            anchors.fill: parent
            HomePage { id: home; anchors.fill: parent; visible: window.page === 0; backend: window.backend; shell: window }
            SettingsPage { id: settingsPage; anchors.fill: parent; visible: window.page !== 0; backend: window.backend; shell: window }
        }

        component HeaderButton: Button {
            id: headerButton
            property string glyph: ""
            implicitWidth: glyph.length ? 42 : contentItem.implicitWidth + 24; implicitHeight: 42; padding: 0
            onClicked: window.sound("select")
            font.pixelSize: 19
            contentItem: Text {
                text: headerButton.text; font: headerButton.font; color: headerButton.hovered || headerButton.activeFocus ? "white" : "#c4ffffff"
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                KnackIcon { anchors.centerIn: parent; width: 25; height: 25; visible: headerButton.glyph.length > 0; symbol: headerButton.glyph || "relic"; ink: "white" }
            }
            background: Rectangle { radius: 21; color: headerButton.hovered ? "#26ffffff" : "transparent"; border.width: headerButton.activeFocus ? 3 : 0; border.color: "white" }
        }
        RowLayout {
            x: window.side; y: 18; visible: window.page === 0; spacing: 12
            Label { text: qsTr("Jogo"); font.pixelSize: 19; font.weight: Font.DemiBold; Layout.rightMargin: 6 }
            HeaderButton {
                objectName: "newsButton"; text: qsTr("Novidades")
                ToolTip.visible: hovered; ToolTip.text: qsTr("Abre a página de versões no navegador.")
                onClicked: Qt.openUrlExternally("https://github.com/Hyant4/Knack-II-pc-port/releases")
            }
        }
        RowLayout {
            anchors.right: parent.right; anchors.rightMargin: window.side; y: 18; spacing: 10
            ActionButton {
                objectName: "launcherUpdateButton"; implicitHeight: 38; primary: true
                visible: backend.launcherUpdate ? backend.launcherUpdate.availableVersion.length > 0 : false
                text: qsTr("Atualizar launcher")
                onClicked: launcherUpdateDialog.open()
            }
            HeaderButton {
                objectName: "uiLanguageButton"; glyph: "language"; Accessible.name: qsTr("Idioma")
                onClicked: languageMenu.open()
                KnackMenu {
                    id: languageMenu; objectName: "uiLanguageMenu"; y: parent.height + 8; implicitWidth: 200
                    Repeater {
                        model: [{label: "PT", code: "pt-BR", name: "Português"},
                                {label: "EN", code: "en-US", name: "English"},
                                {label: "RU", code: "ru-RU", name: "Русский"},
                                {label: "简中", code: "zh-CN", name: "简体中文"}]
                        delegate: KnackMenuItem {
                            required property var modelData
                            objectName: "uiLanguage" + modelData.label
                            text: modelData.name; checkable: true; autoExclusive: true
                            checked: backend.uiLanguage === modelData.code
                            onTriggered: backend.setUiLanguage(modelData.code)
                        }
                    }
                }
            }
            HeaderButton { visible: window.page === 0; glyph: "settings"; Accessible.name: qsTr("Configurações"); onClicked: window.openSettings(1, 0) }
            Label {
                id: clock; objectName: "clock"; font.pixelSize: 18; Layout.leftMargin: 6
                function tick() { text = Qt.formatTime(new Date(), "hh:mm"); }
                Component.onCompleted: tick()
                Timer { interval: 5000; running: window.visible; repeat: true; onTriggered: clock.tick() }
            }
        }

        Row {
            visible: window.page !== 0
            x: window.side; anchors.bottom: parent.bottom; anchors.bottomMargin: 26; spacing: 22
            Label { text: (window.padButtons[0] || "Enter") + "   " + qsTr("Escolher"); font.pixelSize: 13; color: "#b8ffffff" }
            Label { text: (window.padButtons[1] || "Esc") + "   " + qsTr("Voltar"); font.pixelSize: 13; color: "#b8ffffff" }
        }

        Rectangle {
            objectName: "notificationBanner"; visible: backend.notification.length > 0
            anchors.right: parent.right; anchors.rightMargin: window.side; y: 72; z: 5
            width: Math.min(440, parent.width / 2); height: Math.max(52, noticeText.implicitHeight + 26); radius: 14
            color: backend.notificationError ? "#5c2b30" : "#2a3349"; border.color: backend.notificationError ? "#a8585f" : "#4a587a"
            Label {
                id: noticeText; objectName: "notificationText"
                anchors.left: parent.left; anchors.right: dismiss.left; anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 20; anchors.rightMargin: 8
                text: backend.notification; textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 13
                maximumLineCount: 8; elide: Text.ElideRight
            }
            ToolButton { id: dismiss; objectName: "dismissNotification"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: 44; height: 42; text: "×"; font.pixelSize: 18; Accessible.name: qsTr("Fechar notificação"); onClicked: backend.dismissNotification(); background: null }
            // Errors stay until dismissed; ordinary notices leave by themselves.
            Timer {
                id: noticeTimer
                interval: 6000; onTriggered: backend.dismissNotification()
                readonly property string notice: backend.notificationError ? "" : backend.notification
                onNoticeChanged: notice.length ? restart() : stop()
            }
        }
    }
}
