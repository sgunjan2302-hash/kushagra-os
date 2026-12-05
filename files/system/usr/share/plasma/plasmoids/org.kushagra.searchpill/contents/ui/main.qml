import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: false
    Layout.alignment: Qt.AlignVCenter
    Layout.minimumWidth: 156
    Layout.preferredWidth: 174
    Layout.maximumWidth: 184
    Layout.minimumHeight: 38
    Layout.preferredHeight: 38

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    property int cmdSeq: 0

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
        Accessible.role: Accessible.Button
        Accessible.name: "Search apps, files and web"
        onClicked: {
            root.cmdSeq = (root.cmdSeq + 1) % 100000;
            execSource.connectSource("sh -c 'dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.toggleDisplay || nohup /usr/bin/krunner >/dev/null 2>&1 &' # kseq=" + root.cmdSeq);
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "Search"
            subText: "Search apps, files & web (Alt+Space)"
        }

        Rectangle {
            anchors.fill: parent
            radius: 12
            color: searchArea.containsMouse
                ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.16))
                : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.08) : Qt.rgba(1, 1, 1, 0.10))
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
                color: root.fgColor
                opacity: 0.85
            }

            Text {
                Layout.fillWidth: true
                text: "Search anything"
                color: root.fgColor
                opacity: 0.78
                font.family: "sans-serif"
                font.pixelSize: 12
                font.weight: Font.Normal
                elide: Text.ElideRight
            }
        }
    }
}
