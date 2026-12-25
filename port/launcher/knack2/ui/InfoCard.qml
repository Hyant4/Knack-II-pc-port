import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Button {
    id: card
    property string glyph: "relic"
    property string caption: ""
    Layout.fillWidth: true; Layout.minimumWidth: 0
    implicitWidth: 200; implicitHeight: 100
    padding: 18
    onClicked: Window.window.sound("select")
    Accessible.name: caption + ": " + text
    contentItem: ColumnLayout {
        spacing: 12
        RowLayout {
            spacing: 12
            KnackIcon { Layout.preferredWidth: 23; Layout.preferredHeight: 23; symbol: card.glyph; ink: "white" }
            Text { text: card.caption; font.family: card.font.family; font.pixelSize: 14; color: "#c4ffffff"; elide: Text.ElideRight; Layout.fillWidth: true }
        }
        Text { text: card.text; font.family: card.font.family; font.pixelSize: 17; color: "white"; elide: Text.ElideMiddle; Layout.fillWidth: true }
    }
    background: Rectangle {
        radius: 14
        color: card.activeFocus || card.hovered ? "#f22a3349" : "#d91a2030"
        border.width: card.activeFocus ? 3 : 0; border.color: "white"
    }
}
