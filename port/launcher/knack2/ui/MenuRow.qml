import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Button {
    id: control
    property string value: ""
    property string detail: ""
    property string hint: ""
    property bool current: false
    property bool selectOnFocus: false
    implicitHeight: Math.max(56, row.implicitHeight + 22)
    leftPadding: 22; rightPadding: 22
    font.pixelSize: 17
    opacity: enabled ? 1 : 0.4
    Accessible.name: value.length ? text + ": " + value : text
    Accessible.description: hint
    onClicked: Window.window.sound("select")
    contentItem: RowLayout {
        id: row
        spacing: 18
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Text { text: control.text; font: control.font; color: "white"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Text { visible: text.length > 0; text: control.detail; font.family: control.font.family; font.pixelSize: 13; color: "#b8ffffff"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        }
        Text {
            visible: text.length > 0
            text: control.value; font.family: control.font.family; font.pixelSize: 16; color: "#c4ffffff"
            horizontalAlignment: Text.AlignRight; elide: Text.ElideRight
            Layout.maximumWidth: control.width * 0.5
        }
    }
    background: RowSurface {
        control: control
        Rectangle { anchors.fill: parent; radius: 10; color: "#1fffffff"; visible: control.current && !control.activeFocus }
    }
}
