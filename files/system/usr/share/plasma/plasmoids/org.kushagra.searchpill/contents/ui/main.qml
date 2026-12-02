import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: false
    Layout.alignment: Qt.AlignVCenter
    Layout.minimumWidth: 146
    Layout.preferredWidth: 158
    Layout.maximumWidth: 174
    Layout.minimumHeight: 36
    Layout.preferredHeight: 36

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    MouseArea {
        id: searchArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            execSource.connectSource("dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.display || nohup /usr/bin/krunner >/dev/null 2>&1 &");
        }

        Rectangle {
            anchors.fill: parent
            radius: 11
            color: searchArea.containsMouse ? Qt.rgba(1, 1, 1, 0.18) : Qt.rgba(1, 1, 1, 0.10)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.18)
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 10
            spacing: 8

            Kirigami.Icon {
                Layout.preferredWidth: 15
                Layout.preferredHeight: 15
                source: "search"
                isMask: true
                color: Qt.rgba(0.95, 0.97, 1.0, 0.85)
            }

            Text {
                Layout.fillWidth: true
                text: "Search anything"
                color: Qt.rgba(0.95, 0.97, 1.0, 0.78)
                font.family: "Inter"
                font.pixelSize: 12
                font.weight: Font.Normal
                elide: Text.ElideRight
            }
        }

        PC3.ToolTip.visible: searchArea.containsMouse
        PC3.ToolTip.text: "Search apps, files & web (Alt+Space)"
    }
}
