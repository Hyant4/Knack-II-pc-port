import QtQuick
import QtQuick.Controls
import QtQuick.Window

Button {
    id: control
    property bool primary: false
    property bool danger: false
    property string glyph: ""
    readonly property color ink: primary ? "#0b0e17" : "white"
    implicitHeight: 44
    implicitWidth: Math.max(112, contentItem.implicitWidth + 44)
    padding: 12
    font.pixelSize: 15
    font.weight: Font.DemiBold
    opacity: enabled ? 1 : 0.4
    Accessible.name: text
    onClicked: Window.window.sound("select")
    Keys.onPressed: event => Window.window.navigate(event)
    contentItem: Item {
        implicitWidth: content.width
        implicitHeight: content.height
        Row {
            id: content
            anchors.centerIn: parent
            spacing: 10
            KnackIcon {
                visible: control.glyph.length > 0
                symbol: control.glyph
                width: control.text.length ? 19 : 26; height: width
                anchors.verticalCenter: parent.verticalCenter
                ink: control.ink
            }
            Text {
                visible: text.length > 0
                text: control.text
                font: control.font
                color: control.ink
                verticalAlignment: Text.AlignVCenter
            }
        }
    }
    background: Rectangle {
        radius: height / 2
        color: control.primary ? (control.down ? "#cfd3dc" : "white")
             : control.danger ? (control.down ? "#7a2b30" : "#a33a40")
             : control.down ? "#59ffffff" : control.hovered ? "#47ffffff" : "#2effffff"
        Rectangle {
            anchors.fill: parent; anchors.margins: -5
            radius: height / 2; color: "transparent"
            border.width: 3; border.color: "white"
            visible: control.activeFocus
        }
    }
}
