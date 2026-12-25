import QtQuick
import QtQuick.Controls

Menu {
    implicitWidth: 260
    margins: 12; padding: 8
    onOpened: {
        for (let i = 0; i < count; ++i) {
            if (!itemAt(i).enabled) continue;
            currentIndex = i;
            itemAt(i).forceActiveFocus(Qt.TabFocusReason);
            break;
        }
    }
    background: Rectangle { color: "#1d2538"; radius: 14; border.color: "#3b4663" }
}
