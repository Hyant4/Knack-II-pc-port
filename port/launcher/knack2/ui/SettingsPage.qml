import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var backend
    required property var shell
    readonly property alias sidebar: sidebar
    readonly property alias panel: panel
    readonly property var scroller: shell.page === 1 ? settingsScroll.contentItem : shell.page === 3 ? installScroll.contentItem : null
    readonly property int category: shell.page === 1 ? shell.settingsTab : shell.page === 3 ? 3 : 4
    property bool presetsOpen: false
    onCategoryChanged: settingsScroll.contentItem.contentY = 0

    function categoryItem() { return categories.itemAt(category); }

    component Hint: Label { color: "#b8ffffff"; wrapMode: Text.WordWrap; textFormat: Text.PlainText; lineHeight: 1.2; Layout.fillWidth: true; font.pixelSize: 13 }
    component PanelHint: Hint { Layout.leftMargin: 22; Layout.rightMargin: 22; Layout.bottomMargin: 8 }
    component GroupTitle: Label { font.pixelSize: 15; color: "#b8ffffff"; Layout.fillWidth: true; Layout.leftMargin: 22; Layout.topMargin: 18; Layout.bottomMargin: 6; wrapMode: Text.WordWrap }
    component Choice: OptionSelect { Layout.fillWidth: true }
    component Toggle: OptionSwitch { Layout.fillWidth: true }
    component ActionRow: MenuRow { Layout.fillWidth: true }
    component DriverChoice: Choice {
        required property string key
        visible: root.shell.gpuAdvanced
        model: [qsTr("Padrão"), qsTr("Desligado"), qsTr("Ligado")]
        selectedIndex: ["auto", "0", "1"].indexOf(root.backend.settings[key])
        enabled: root.backend.editable
        onActivated: root.backend.setSetting(key, ["auto", "0", "1"][currentIndex])
    }

    ColumnLayout {
        id: sidebar
        x: root.shell.side - 22; y: 26
        width: Math.min(320, root.width * 0.27)
        spacing: 2
        RowLayout {
            Layout.bottomMargin: 34; spacing: 12
            ActionButton { objectName: "backButton"; implicitWidth: 44; glyph: "back"; Accessible.name: qsTr("Voltar"); onClicked: root.shell.page = 0 }
            Label { text: qsTr("Configurações"); font.pixelSize: 26; font.weight: Font.Light; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 16; Layout.fillWidth: true }
        }
        Repeater {
            id: categories
            model: [qsTr("Geral"), qsTr("Vídeo"), qsTr("Controles"), qsTr("Instalação"), qsTr("Logs e diagnóstico")]
            delegate: MenuRow {
                required property int index
                required property string modelData
                objectName: index < 3 ? "settingsTab" + index : index === 3 ? "categoryInstall" : "categoryLogs"
                Layout.fillWidth: true
                text: modelData; font.pixelSize: 18
                current: root.category === index; selectOnFocus: true
                onClicked: root.shell.openCategory(index)
            }
        }
    }

    ColumnLayout {
        id: panel
        anchors.left: sidebar.right; anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.leftMargin: root.shell.side > 40 ? 50 : 20; anchors.rightMargin: root.shell.side
        anchors.topMargin: 96; anchors.bottomMargin: 18
        spacing: 12
        StackLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            currentIndex: [0, 0, 0, 1, 2][root.category]
            ScrollView {
                id: settingsScroll; objectName: "settingsScroll"
                clip: true; contentWidth: availableWidth
                ColumnLayout {
                    width: settingsScroll.availableWidth; spacing: 2
                    // ScrollView would use the arrows to scroll.
                    Keys.onPressed: event => root.shell.navigate(event)

                    // Geral
                    ColumnLayout {
                        visible: root.shell.settingsTab === 0
                        Layout.fillWidth: true; spacing: 2
                        Choice {
                            objectName: "languageSelect"
                            label: qsTr("Idioma do jogo")
                            hint: qsTr("Idioma do jogo aplicado na próxima sessão. Valide a pasta para conferir os idiomas instalados.") + " " + qsTr("Use o seletor no topo para trocar o idioma do launcher.")
                            model: backend.languageOptions
                            textRole: "label"
                            valueRole: "code"
                            selectedIndex: backend.languageIndex
                            enabled: backend.editable && count > 0
                            onActivated: backend.setLanguage(currentValue)
                        }
                        Choice {
                            objectName: "playerCount"
                            visible: !backend.isDemo
                            label: qsTr("Jogadores locais")
                            hint: qsTr("Para jogar em cooperativo, selecione dois jogadores e conecte dois controles.") + " " + qsTr("Progresso compartilhado entre solo e cooperativo.")
                            model: [qsTr("Um jogador (padrão)"), qsTr("Dois jogadores")]
                            selectedIndex: backend.isDemo ? 0 : backend.players - 1
                            enabled: !backend.isDemo && backend.editable
                            onActivated: backend.setPlayers(currentIndex + 1)
                        }
                        Toggle {
                            objectName: "menuSounds"
                            text: qsTr("Sons do menu")
                            hint: qsTr("Toca efeitos sonoros ao navegar pelo launcher. Não muda o som do jogo.")
                            checked: backend.menuSounds
                            onToggled: backend.setMenuSounds(checked)
                        }
                        Toggle {
                            objectName: "discordPresence"
                            visible: !backend.isDemo
                            text: "Discord Rich Presence"
                            hint: qsTr("Mostra no seu perfil do Discord que você está jogando.")
                            checked: backend.discordPresence
                            onToggled: backend.setDiscordPresence(checked)
                        }
                        ColumnLayout {
                            objectName: "launcherUpdateSection"
                            visible: backend.launcherUpdate !== null && backend.launcherUpdate.supported
                            Layout.fillWidth: true; spacing: 2
                            Toggle {
                                objectName: "automaticUpdateCheck"
                                text: qsTr("Procurar atualizações ao abrir")
                                hint: qsTr("A consulta ao GitHub não envia dados do jogo nem dos saves.")
                                checked: backend.launcherUpdate ? backend.launcherUpdate.automatic : false
                                onToggled: backend.launcherUpdate.setAutomatic(checked)
                            }
                            ActionRow {
                                objectName: "checkLauncherUpdate"
                                text: qsTr("Procurar agora")
                                hint: qsTr("A consulta ao GitHub não envia dados do jogo nem dos saves.")
                                detail: !backend.launcherUpdate ? "" : backend.launcherUpdate.status.length ? backend.launcherUpdate.status
                                    : backend.launcherUpdate.availableVersion.length ? qsTr("Versão disponível: ") + "V" + backend.launcherUpdate.availableVersion : ""
                                enabled: backend.launcherUpdate ? !backend.launcherUpdate.checking && !backend.launcherUpdate.busy : false
                                onClicked: backend.launcherUpdate.check()
                            }
                        }
                    }

                    // Vídeo
                    ColumnLayout {
                        visible: root.shell.settingsTab === 1
                        Layout.fillWidth: true; spacing: 2
                        Choice {
                            objectName: "gpuDevice"
                            visible: backend.gpuDevices.length > 1 || backend.settings.gpu_device !== "auto"
                            readonly property string saved: backend.settings.gpu_device
                            readonly property var listed: ["auto"].concat(backend.gpuDevices.map(gpu => gpu.id))
                            readonly property var choices: listed.includes(saved) ? listed : listed.concat(saved)
                            label: qsTr("Placa de vídeo")
                            model: [qsTr("Automática")].concat(backend.gpuDevices.map(gpu => gpu.name), listed.includes(saved) ? [] : ["GPU " + saved])
                            selectedIndex: choices.indexOf(saved)
                            onActivated: backend.setSetting("gpu_device", choices[currentIndex])
                        }
                        Choice {
                            objectName: "displayMode"
                            label: qsTr("Modo de janela")
                            hint: qsTr("Aplica na próxima sessão e ajusta à área útil da tela. Tela cheia e sem borda usam a resolução do desktop.")
                            model: [qsTr("Janela"), qsTr("Sem bordas"), qsTr("Tela cheia")]
                            selectedIndex: ["windowed", "borderless", "fullscreen"].indexOf(backend.settings.display_mode)
                            onActivated: backend.setSetting("display_mode", ["windowed", "borderless", "fullscreen"][currentIndex])
                        }
                        Choice {
                            objectName: "windowResolution"
                            label: qsTr("Resolução da janela")
                            hint: qsTr("Aplica na próxima sessão e ajusta à área útil da tela. Tela cheia e sem borda usam a resolução do desktop.")
                            model: [qsTr("Automática (ajustar à tela)"), "1280 × 720 (720p)", "1600 × 900 (900p)", "1920 × 1080 (1080p)", "2560 × 1440 (1440p)", "3840 × 2160 (4K)", "2560 × 1080", "3440 × 1440", "3840 × 1600", "5120 × 1440", "5120 × 2160", "7680 × 2160"]
                            enabled: backend.settings.display_mode === "windowed"
                            selectedIndex: backend.windowResolutions.indexOf(backend.settings.window_resolution)
                            onActivated: backend.setSetting("window_resolution", backend.windowResolutions[currentIndex])
                        }
                        Choice {
                            objectName: "aspectRatio"
                            label: qsTr("Proporção e campo de visão")
                            hint: qsTr("Ultrawide amplia o campo de visão horizontal e preserva a proporção da interface. Aplica na próxima sessão.")
                            model: [qsTr("Automática (monitor)"), "16:9", "21:9", "32:9"]
                            selectedIndex: ["auto", "16:9", "21:9", "32:9"].indexOf(backend.settings.aspect_ratio)
                            enabled: backend.editable
                            onActivated: backend.setSetting("aspect_ratio", ["auto", "16:9", "21:9", "32:9"][currentIndex])
                        }
                        Choice {
                            objectName: "fpsLimit"
                            label: qsTr("Limite de FPS")
                            hint: qsTr("Acima de 60, o movimento fica mais suave sem acelerar o jogo. Exige mais da placa de vídeo e aparece em monitores acima de 60 Hz.")
                            model: ["30 FPS", "60 FPS", "120 FPS", qsTr("Sem limite")]
                            // 240 comes from older versions; the runtime reads it as 120.
                            selectedIndex: ({"30": 0, "60": 1, "120": 2, "240": 2, "0": 3})[backend.settings.fps_limit] ?? 1
                            onActivated: backend.setSetting("fps_limit", [30, 60, 120, 0][currentIndex])
                        }
                        Toggle { objectName: "vsync"; text: qsTr("VSync"); checked: backend.settings.vsync === "1"; onToggled: backend.setSetting("vsync", checked) }
                        Toggle {
                            objectName: "asyncShaders"
                            text: qsTr("Compilar shaders em segundo plano")
                            hint: qsTr("Reduz travadas na primeira vez em cada área. Objetos podem sumir por um instante. Aplica na próxima sessão.")
                            checked: backend.settings.async_shaders === "1"
                            onToggled: backend.setSetting("async_shaders", checked)
                        }
                        GroupTitle { text: qsTr("Imagem e apresentação") }
                        Choice {
                            objectName: "internalResolution"
                            label: qsTr("Resolução interna (próxima sessão)")
                            hint: qsTr("1440p e 4K usam a resolução nativa do jogo até a imagem final. A janela se ajusta ao monitor. Opções menores reduzem a cena e mantêm saída 1080p. Uma escolha manual substitui o preset do FSR.")
                            model: [qsTr("Automática (FSR / 1080p)"), "1280 × 720 (720p)", "1600 × 900 (900p)", "1920 × 1080 (1080p)", "2560 × 1440 (1440p)", "3840 × 2160 (2160p)"]
                            selectedIndex: backend.internalResolutions.indexOf(backend.settings.internal_resolution)
                            onActivated: backend.setSetting("internal_resolution", backend.internalResolutions[currentIndex])
                        }
                        Choice {
                            objectName: "temporalUpscaler"
                            label: qsTr("FSR temporal")
                            hint: qsTr("FSR temporal processa a cena antes da interface. FSR 4 prioriza a imagem e pode reduzir o FPS; em GPU sem suporte, usa FSR 3.1.")
                            enabled: backend.settings.antialiasing !== "off"
                            model: [qsTr("Desligado"), "FSR 3.1", "FSR 4"]
                            selectedIndex: ["off", "fsr3", "fsr4"].indexOf(backend.settings.upscaler)
                            onActivated: backend.setSetting("upscaler", ["off", "fsr3", "fsr4"][currentIndex])
                        }
                        Choice {
                            objectName: "temporalPreset"
                            readonly property bool upscaling: backend.settings.upscaler !== "off"
                            label: upscaling ? qsTr("Qualidade do FSR temporal") : qsTr("Suavização (próxima sessão)")
                            hint: upscaling ? qsTr("FSR temporal processa a cena antes da interface. FSR 4 prioriza a imagem e pode reduzir o FPS; em GPU sem suporte, usa FSR 3.1.")
                                : qsTr("Desligado remove o AA temporal nativo e seu jitter. Exige reiniciar, resolução interna 1080p ou maior e FSR temporal desligado. FSR1 e nitidez continuam independentes.")
                            enabled: upscaling ? backend.settings.internal_resolution === "auto"
                                : ["auto", "1920x1080", "2560x1440", "3840x2160"].indexOf(backend.settings.internal_resolution) >= 0
                            model: upscaling ? ["Native AA", qsTr("Qualidade"), qsTr("Equilibrado"), qsTr("Desempenho")] : ["Native AA", qsTr("Desligado")]
                            selectedIndex: upscaling ? Number(backend.settings.preset) : backend.settings.antialiasing === "off" ? 1 : 0
                            onActivated: {
                                if (upscaling) backend.setSetting("preset", currentIndex);
                                else backend.setSetting("antialiasing", ["native", "off"][currentIndex]);
                            }
                        }
                        Toggle {
                            objectName: "fsr1"; text: qsTr("FSR1 espacial")
                            hint: qsTr("FSR 1 amplia a imagem para saídas maiores, preservando a proporção. Resolução da janela não altera a renderização interna nem garante mais FPS.")
                            checked: backend.settings.fsr1 === "1"; onToggled: backend.setSetting("fsr1", checked)
                        }
                        Toggle { objectName: "rcas"; text: qsTr("Nitidez RCAS"); checked: backend.settings.rcas === "1"; onToggled: backend.setSetting("rcas", checked) }
                        RowSurface {
                            control: rcasSlider
                            Layout.fillWidth: true; Layout.preferredHeight: 56
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 22; anchors.rightMargin: 22; spacing: 18
                                opacity: rcasSlider.enabled ? 1 : 0.4
                                Label { text: qsTr("Intensidade RCAS"); font.pixelSize: 17; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                Label { objectName: "rcasPercent"; text: backend.settings.rcas_strength + "%"; font.pixelSize: 16; color: "#c4ffffff" }
                                Slider {
                                    id: rcasSlider
                                    objectName: "rcasStrength"
                                    property string hint: ""
                                    Layout.preferredWidth: 220
                                    from: 0; to: 100; stepSize: 1
                                    enabled: backend.settings.rcas === "1"
                                    value: Number(backend.settings.rcas_strength)
                                    Accessible.name: qsTr("Intensidade RCAS")
                                    onMoved: backend.setRcasStrength(value)
                                    background: Rectangle {
                                        x: rcasSlider.leftPadding; y: (rcasSlider.height - height) / 2
                                        width: rcasSlider.availableWidth; height: 6; radius: 3; color: "#40ffffff"
                                        Rectangle { width: rcasSlider.visualPosition * parent.width; height: 6; radius: 3; color: "white" }
                                    }
                                    handle: Rectangle {
                                        x: rcasSlider.leftPadding + rcasSlider.visualPosition * (rcasSlider.availableWidth - width)
                                        y: (rcasSlider.height - height) / 2
                                        width: 22; height: 22; radius: 11; color: "white"
                                    }
                                }
                            }
                        }
                        Choice {
                            objectName: "gpuReadbacks"
                            label: qsTr("Precisão da GPU")
                            hint: qsTr("Preciso prioriza partículas e destroços corretos. Modos mais rápidos podem causar falhas visuais. Aplica na próxima sessão.")
                            model: [qsTr("Rápido (sem partículas da GPU)"), qsTr("Intermediário"), qsTr("Preciso (recomendado)")]
                            selectedIndex: Number(backend.settings.gpu_readbacks)
                            onActivated: backend.setSetting("gpu_readbacks", ["0", "1", "2"][currentIndex])
                        }
                        Toggle {
                            objectName: "eagerReadback"
                            text: qsTr("Leitura antecipada da GPU")
                            hint: qsTr("Antecipa a leitura dos resultados da GPU. Disponível no modo Preciso; aplica na próxima sessão.")
                            enabled: backend.settings.gpu_readbacks === "2"
                            checked: backend.settings.eager_readback === "1"
                            onToggled: backend.setSetting("eager_readback", checked)
                        }
                        GroupTitle { text: qsTr("Predefinições de compatibilidade") }
                        ActionRow {
                            objectName: "gpuPresetCurrent"
                            text: qsTr("Predefinição atual: ") + root.shell.gpuPresetLabel
                            value: root.presetsOpen ? qsTr("Ocultar ajustes") : qsTr("Mostrar ajustes")
                            hint: qsTr("Confira os ajustes descritos em cada perfil. O preset de desempenho GTX 1060 altera resolução interna, FSR e precisão da GPU. Salve e reinicie o jogo.")
                            onClicked: root.presetsOpen = !root.presetsOpen
                        }
                        Repeater {
                            model: backend.gpuPresets
                            delegate: MenuRow {
                                required property var modelData
                                objectName: "gpuPreset_" + modelData.id
                                Layout.fillWidth: true; Layout.leftMargin: 22
                                visible: root.presetsOpen
                                enabled: backend.editable
                                text: modelData.label + (modelData.experimental ? " · " + qsTr("Experimental") : "")
                                detail: modelData.when + " " + modelData.changes
                                value: current ? qsTr("Selecionado") : qsTr("Aplicar perfil")
                                current: backend.gpuPresetId === modelData.id
                                hint: qsTr("Perfis de teste não garantem corrigir falhas. Para manter a escolha após fechar o launcher, salve as configurações.")
                                onClicked: backend.applyGpuPreset(modelData.id)
                            }
                        }
                        ColumnLayout {
                            objectName: "gtx1060DiagnosticSection"
                            readonly property bool capturing: ["capture", "capture_linear"].indexOf(backend.gtx1060Diagnostic) >= 0
                            id: gtx1060Section
                            visible: backend.gpuPresetId === "gtx_1060_black_texture"
                            Layout.fillWidth: true; spacing: 2
                            Choice {
                                objectName: "gtx1060Diagnostic"
                                label: qsTr("Diagnóstico opcional GTX 1060")
                                model: [qsTr("Desligado"), qsTr("1 — Cache novo por sessão"),
                                        qsTr("2 — Cache novo + compilação síncrona"), qsTr("3 — Capturar um quadro (F11)"),
                                        qsTr("4 — Captura + readback linear (F11)")]
                                selectedIndex: ["off", "cache", "cache_sync", "capture", "capture_linear"].indexOf(backend.gtx1060Diagnostic)
                                enabled: backend.editable
                                onActivated: backend.setGtx1060Diagnostic(["off", "cache", "cache_sync", "capture", "capture_linear"][currentIndex])
                            }
                            PanelHint { text: gtx1060Section.capturing
                                ? qsTr("Na cena afetada, pressione F11 uma vez. A captura pode pausar o jogo e grava até 128 MiB em 13 imagens. Cache e compilação mantêm seus ajustes; inicie outra sessão para repetir.")
                                : qsTr("Compare a mesma cena: primeiro cache novo, depois compilação síncrona. Cada partida de teste usa cache separado; o cache habitual é preservado. A compilação síncrona pode causar pausas.") }
                            PanelHint {
                                visible: gtx1060Section.capturing
                                text: qsTr("Compare os modos 3 e 4 na mesma cena, em sessões separadas. O modo 3 desliga readback linear; o modo 4 liga. Demais ajustes são mantidos. Envie os dois ZIPs.")
                            }
                            PanelHint {
                                visible: gtx1060Section.capturing
                                text: qsTr("Depois da captura, encerre o jogo e vá a Logs e diagnóstico → Abrir pasta para enviar.")
                            }
                        }
                        ActionRow {
                            objectName: "gpuAdvancedToggle"
                            text: qsTr("Diagnóstico avançado")
                            value: root.shell.gpuAdvanced ? qsTr("Ocultar ajustes") : qsTr("Mostrar ajustes")
                            hint: qsTr("Mude uma opção por vez e reinicie o jogo para comparar. Padrão mantém o comportamento do port.")
                            checkable: true; checked: root.shell.gpuAdvanced
                            onToggled: root.shell.gpuAdvanced = checked
                        }
                        DriverChoice {
                            objectName: "gpuDiagnosticPipelineBinaries"; key: "pipeline_binaries"
                            label: qsTr("Cache binário de pipelines")
                            hint: qsTr("O cache reutiliza programas gráficos compilados pelo driver. Desligar pode aumentar pausas de compilação.")
                        }
                        DriverChoice {
                            objectName: "gpuDiagnosticBp06"; key: "bp06"
                            label: qsTr("Reconvergência de shaders (BP06)")
                            hint: qsTr("BP06 muda como tarefas de shaders voltam a executar juntas. Desligar pode alterar efeitos visuais.")
                        }
                        DriverChoice {
                            objectName: "gpuDiagnosticComputeAsync"; key: "compute_async_build"
                            label: qsTr("Compilação compute em segundo plano")
                            hint: qsTr("Desligar a compilação compute em segundo plano pode aumentar pausas ao carregar conteúdo.")
                        }
                        DriverChoice {
                            objectName: "gpuDiagnosticBarrierMerge"; key: "barrier_merge"
                            label: qsTr("Junção de barreiras de imagem")
                            enabled: backend.editable && backend.gpuPresetId === "rx580_barriers"
                        }
                        DriverChoice {
                            objectName: "gpuDiagnosticBarrierTrace"; key: "barrier_trace"
                            label: qsTr("Diagnóstico de barreiras de imagem")
                            hint: qsTr("Registra lotes grandes no log, com limite de mensagens. Padrão deixa desligado. Reinicie para aplicar.")
                            enabled: backend.editable && backend.gpuPresetId === "rx580_barriers"
                        }
                        PanelHint { visible: root.shell.gpuAdvanced; text: qsTr("Selecione o preset RX 580 para usar as correções específicas. Trocar de preset as desativa na próxima sessão.") }
                    }

                    // Controles
                    ColumnLayout {
                        visible: root.shell.settingsTab === 2
                        Layout.fillWidth: true; spacing: 2
                        Toggle { objectName: "mouseEnabled"; text: qsTr("Mouse no analógico direito"); checked: backend.settings.mouse_enabled === "1"; onToggled: backend.setSetting("mouse_enabled", checked) }
                        Toggle { text: qsTr("Inverter eixo Y do mouse"); checked: backend.settings.mouse_invert_y === "1"; enabled: backend.settings.mouse_enabled === "1"; onToggled: backend.setSetting("mouse_invert_y", checked) }
                        PanelHint { Layout.topMargin: 8; text: qsTr("Controle: detecção automática via SDL.\nTeclado padrão: WASD para mover; setas para esquivar.\nEspaço: cruz · Shift esquerdo: círculo · E: quadrado · Q: triângulo\nEnter: Options · I / J / K / L: direcional") }
                        ControllerGuide { objectName: "controllerGuide"; backend: root.backend; motionAllowed: root.shell.motionAllowed; Layout.fillWidth: true; Layout.leftMargin: 22; Layout.rightMargin: 22; Layout.topMargin: 12; Layout.preferredHeight: 640 }
                    }
                }
            }

            // Instalação
            ScrollView {
                id: installScroll; clip: true; contentWidth: availableWidth
                ColumnLayout {
                    width: installScroll.availableWidth; spacing: 2
                    Keys.onPressed: event => root.shell.navigate(event)
                    RowSurface {
                        control: pathInput
                        Layout.fillWidth: true; Layout.preferredHeight: 56; Layout.bottomMargin: 6
                        Rectangle { anchors.fill: parent; radius: 10; color: "#14ffffff" }
                        TextField {
                            id: pathInput; objectName: "gamePath"
                            property string hint: qsTr("América: CUSA08014 01.00 ou 01.01. Europa: CUSA07670 01.01. China: CUSA08096 01.01 (experimental).")
                            anchors.fill: parent; leftPadding: 22; rightPadding: 22; font.pixelSize: 16; background: null; color: "white"
                            placeholderText: qsTr("Pasta do Knack II"); text: backend.gameDir
                            selectByMouse: true; enabled: backend.editable; Accessible.name: qsTr("Pasta do jogo")
                            onEditingFinished: if (text !== backend.gameDir) backend.selectFolder(text)
                            onAccepted: { backend.selectFolder(text); backend.validateFolder(); }
                        }
                    }
                    ActionRow {
                        text: qsTr("Escolher pasta"); enabled: backend.editable; onClicked: root.shell.chooseFolder()
                        hint: qsTr("América: CUSA08014 01.00 ou 01.01. Europa: CUSA07670 01.01. China: CUSA08096 01.01 (experimental).")
                    }
                    ActionRow {
                        objectName: "validateButton"; enabled: backend.editable
                        text: backend.validating ? qsTr("Validando…") : qsTr("Validar")
                        value: backend.installation
                        onClicked: { if (pathInput.text !== backend.gameDir) backend.selectFolder(pathInput.text); backend.validateFolder(); }
                    }
                    PanelHint {
                        objectName: "validationMessage"; text: backend.validationText
                        color: backend.validationState === "invalid" ? "#ffb4ab"
                            : backend.validationState === "unverified" ? "#ffd58a"
                            : backend.validationState === "valid" ? "#b4e0b0" : "#b8ffffff"
                    }
                    ColumnLayout {
                        visible: !backend.isDemo; Layout.fillWidth: true; spacing: 2
                        ActionRow { objectName: "extractBaseButton"; text: qsTr("Extrair jogo-base (.pkg)"); enabled: backend.editable; onClicked: root.shell.chooseBasePackage() }
                        ActionRow { objectName: "installUpdateButton"; text: qsTr("Instalar update (.pkg)"); enabled: backend.editable; onClicked: root.shell.chooseUpdatePackage() }
                        ActionRow { objectName: "restoreUpdateButton"; text: qsTr("Restaurar backup"); enabled: backend.editable; onClicked: root.shell.confirmRestore() }
                        ActionRow { text: qsTr("Abrir backup"); enabled: backend.editable; onClicked: backend.updateManager.openBackup() }
                        ActionRow { objectName: "cancelUpdateButton"; text: qsTr("Cancelar operação PKG"); visible: backend.updateManager ? backend.updateManager.busy : false; onClicked: backend.updateManager.cancel() }
                        PanelHint { objectName: "updateStatus"; text: backend.updateManager ? backend.updateManager.status : "" }
                    }
                }
            }

            // Logs e diagnóstico
            ColumnLayout {
                spacing: 10
                Hint { text: qsTr("Sessão: ") + backend.sessionId + (backend.isDemo ? "" : "\n" + backend.sessionDetails) }
                Hint { visible: !backend.isDemo; text: backend.isDemo ? "" : qsTr("Saída: ") + backend.outputText; font.pixelSize: 11 }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    visible: !backend.isDemo && (["capture", "capture_linear"].indexOf(backend.gtx1060Diagnostic) >= 0 || backend.captureDirectory !== "")
                    Hint {
                        objectName: "captureLocation"
                        text: backend.isDemo ? "" : backend.captureDirectory !== ""
                              ? qsTr("Pasta da captura: ") + backend.captureDirectory
                              : qsTr("A pasta da captura aparecerá aqui após iniciar a sessão de diagnóstico.")
                    }
                    ActionButton {
                        objectName: "openCaptureFolder"
                        text: qsTr("Abrir pasta para enviar"); glyph: "folder"
                        enabled: !backend.isDemo && backend.captureDirectory !== ""
                        onClicked: backend.openCaptureFolder()
                    }
                    Hint { text: qsTr("Após F11, encerre o jogo. Comprima a pasta session-* inteira e anexe o ZIP à issue. Inclua gtx1060-capture, session.json e os logs.") }
                }
                Flow {
                    Layout.fillWidth: true; Layout.margins: 6; spacing: 14
                    ActionButton { text: qsTr("Copiar logs"); glyph: "copy"; onClicked: backend.copyLogs() }
                    ActionButton { objectName: "showErrors"; text: qsTr("Ver erros"); glyph: "alert"; onClicked: root.shell.showErrors() }
                    ActionButton { text: qsTr("Abrir pasta de logs"); glyph: "folder"; visible: !backend.isDemo; onClicked: backend.openLogs() }
                    ActionButton { text: qsTr("Simular erro"); visible: backend.isDemo; enabled: backend.state === "RUNNING"; onClicked: backend.simulateError() }
                }
                RowLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14; uniformCellSizes: true
                    LogPanel { Layout.fillWidth: true; Layout.fillHeight: true; title: qsTr("Supervisor"); logModel: backend.supervisorLogs; emptyText: qsTr("Inicie uma sessão para acompanhar os eventos.") }
                    LogPanel { Layout.fillWidth: true; Layout.fillHeight: true; title: backend.isDemo ? qsTr("Guest (sintético)") : qsTr("Jogo"); logModel: backend.guestLogs; emptyText: qsTr("Inicie uma sessão para acompanhar os eventos.") }
                }
                Hint { text: qsTr("500 linhas por painel. Linhas descartadas por excesso de entrada: ") + backend.droppedLogs; font.pixelSize: 11 }
            }
        }
        RowLayout {
            visible: root.shell.page !== 2
            Layout.fillWidth: true; Layout.preferredHeight: 62; Layout.maximumHeight: 62; spacing: 20
            Hint {
                objectName: "rowDescription"
                Layout.leftMargin: 22; Layout.fillHeight: true
                text: root.shell.description; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter; maximumLineCount: 3
            }
            ActionButton {
                objectName: "saveDemoSettings"; visible: root.shell.page === 1
                Layout.rightMargin: 6
                text: backend.isDemo ? qsTr("Salvar na demonstração") : qsTr("Salvar configurações")
                glyph: "save"; primary: true; enabled: backend.editable; onClicked: backend.saveSettings()
            }
        }
    }
}
