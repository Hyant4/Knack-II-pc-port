import QtQuick
import QtQuick.Controls
import QtQuick.Window

Switch {
    id: control
    property string hint: ""
    implicitHeight: Math.max(56, contentItem.implicitHeight + 22)
    leftPadding: 22; rightPadding: 22
    font.pixelSize: 17
    opacity: enabled ? 1 : 0.4
    Accessible.name: text
    Accessible.description: hint
    onToggled: Window.window.sound("select")
    indicator: Rectangle {
        x: control.width - width - 22
        y: (control.height - height) / 2
        width: 52; height: 29; radius: 15
        color: control.checked ? "white" : "transparent"
        border.width: 2; border.color: "white"
        Rectangle {
            x: control.checked ? 28 : 5
            y: 5
            width: 19; height: 19; radius: 10
            color: control.checked ? "#0b0e17" : "white"
            Behavior on x { NumberAnimation { duration: 90 } }
        }
    }
    contentItem: Text {
        rightPadding: 72
        text: control.text
        color: "white"
        font: control.font
        wrapMode: Text.WordWrap
        verticalAlignment: Text.AlignVCenter
    }
    background: RowSurface { control: control }
}
