import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 20
    Layout.preferredWidth: 20
    Layout.maximumWidth: 20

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
        id: hit
        anchors.centerIn: parent
        width: 20
        height: 22
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "AI Companion"
        onClicked: {
            root.cmdSeq = (root.cmdSeq + 1) % 100000;
            execSource.connectSource("nohup /usr/bin/k-ai-drawer >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "AI साथी"
            subText: "0 MB idle until clicked"
        }

        Rectangle {
            anchors.fill: parent
            radius: 5
            color: hit.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : "transparent"
        }

        Image {
            anchors.centerIn: parent
            width: 16
            height: 16
            source: Qt.resolvedUrl("aiorb.svg")
            sourceSize.width: 32
            sourceSize.height: 32
            fillMode: Image.PreserveAspectFit
            smooth: true
        }
    }
}
