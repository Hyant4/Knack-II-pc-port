import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ComboBox {
    id: control
    property string label: ""
    property string hint: ""
    // Bind this instead of currentIndex: ComboBox resets currentIndex when the model is retranslated.
    property int selectedIndex: 0
    currentIndex: selectedIndex
    onModelChanged: Qt.callLater(restoreIndex)
    onActivated: {
        Window.window.sound("select");
        Qt.callLater(restoreIndex);  // Shows the saved value again if the choice was refused.
    }
    function restoreIndex() {
        currentIndex = Qt.binding(function() { return selectedIndex; });
    }
    implicitHeight: label.length ? Math.max(56, contentItem.implicitHeight + 22) : 42
    leftPadding: label.length ? 22 : 14
    rightPadding: label.length ? 44 : 34
    font.pixelSize: label.length ? 17 : 14
    opacity: enabled ? 1 : 0.4
    Accessible.name: label
    Accessible.description: hint
    // Without this, a closed ComboBox changes its value with the arrows used to move between rows.
    // Enter opens on release: ComboBox would close a list opened on the press.
    property bool opening: false
    Keys.onPressed: event => {
        opening = !popup.visible && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter);
        if (opening) event.accepted = true;
        else Window.window.navigate(event);
    }
    Keys.onReleased: event => {
        if (!opening || event.isAutoRepeat) return;
        opening = false;
        popup.open();
        event.accepted = true;
    }
    contentItem: RowLayout {
        spacing: 18
        Text {
            visible: control.label.length > 0
            text: control.label; font: control.font; color: "white"
            wrapMode: Text.WordWrap; Layout.fillWidth: true
        }
        Text {
            text: control.displayText
            font.family: control.font.family; font.pixelSize: control.label.length ? 16 : 14
            color: control.label.length ? "#c4ffffff" : "white"
            elide: Text.ElideRight
            Layout.fillWidth: !control.label.length
            Layout.maximumWidth: control.label.length ? control.width * 0.5 : -1
        }
    }
    indicator: Canvas {
        x: control.width - width - (control.label.length ? 22 : 14)
        y: (control.height - height) / 2
        width: 11
        height: 7
        onPaint: {
            const c = getContext("2d");
            c.clearRect(0, 0, width, height);
            c.beginPath(); c.moveTo(1,1); c.lineTo(5.5,5.5); c.lineTo(10,1);
            c.strokeStyle = "#ffffff"; c.lineWidth = 1.6; c.stroke();
        }
    }
    background: RowSurface {
        control: control
        Rectangle { anchors.fill: parent; radius: 10; color: "#1fffffff"; visible: !control.label.length && !control.activeFocus }
    }
    delegate: ItemDelegate {
        id: choice
        required property int index
        width: ListView.view.width; implicitHeight: 44
        highlighted: control.highlightedIndex === index
        text: control.textAt(index)
        contentItem: Text {
            leftPadding: 8; text: choice.text; color: "white"; elide: Text.ElideRight
            font.family: control.font.family; font.pixelSize: 15
            font.weight: control.currentIndex === choice.index ? Font.DemiBold : Font.Normal
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 8; color: choice.highlighted ? "#26ffffff" : "transparent"
            border.width: choice.highlighted ? 2 : 0; border.color: "white"
        }
    }
    popup: Popup {
        onAboutToShow: control.Window.window.sound("select")
        x: control.width - width; y: control.height + 4
        width: control.label.length ? Math.min(control.width, 420) : Math.max(control.width, 240)
        height: Math.min(contentItem.implicitHeight + 16, control.Window.height - 24)
        margins: 12; padding: 8
        contentItem: ListView {
            clip: true; implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            ScrollBar.vertical: ScrollBar { }
        }
        background: Rectangle { color: "#1d2538"; radius: 14; border.color: "#3b4663" }
    }
}
