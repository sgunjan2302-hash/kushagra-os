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
    Layout.fillHeight: true
    Layout.minimumWidth: Math.ceil(pillRow.implicitWidth) + 16
    Layout.preferredWidth: Math.ceil(pillRow.implicitWidth) + 16
    Layout.maximumWidth: Math.ceil(pillRow.implicitWidth) + 24

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    property bool aiModelActive: false
    property int cmdSeq: 0

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("systemctl --user is-active") !== -1) {
                root.aiModelActive = String(data["stdout"] || "").trim() === "active";
            }
            disconnectSource(source);
        }
    }

    function probeAiState() {
        execSource.connectSource("systemctl --user is-active --quiet k-ai-engine.service && echo active || echo idle");
    }

    Timer {
        interval: 20000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.probeAiState()
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    RowLayout {
        id: pillRow
        anchors.verticalCenter: parent.verticalCenter
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 6

        MouseArea {
            id: aiPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(aiInner.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(aiInner.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Open Ai साथी Drawer"
            onClicked: root.runDetached("/usr/bin/k-ai-drawer")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Ai साथी"
                subText: root.aiModelActive
                    ? "Local model active · Click to open (Meta+Space)"
                    : "0 MB idle · Click to open (Meta+Space)"
            }

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: aiPill.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.16))
                    : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.08) : Qt.rgba(1, 1, 1, 0.08))
                border.width: 1
                border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.18) : Qt.rgba(1, 1, 1, 0.14)
            }

            RowLayout {
                id: aiInner
                anchors.centerIn: parent
                spacing: 5
                Kirigami.Icon {
                    Layout.preferredWidth: 15
                    Layout.preferredHeight: 15
                    source: "k-ai-assistant"
                    isMask: false
                }
                Text {
                    text: "Ai साथी"
                    color: root.fgColor
                    font.family: "sans-serif"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    width: 6
                    height: 6
                    radius: 3
                    color: root.aiModelActive
                        ? "#34D399"
                        : (root.lightSurface ? "#64748B" : "#94A3B8")
                }
            }
        }

        MouseArea {
            id: langPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(langText.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(langText.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Toggle Input Language (Fcitx5)"
            onClicked: root.runDetached("sh -c '/usr/bin/fcitx5-remote -t >/dev/null 2>&1 || /usr/bin/dbus-send --session --type=method_call --dest=org.fcitx.Fcitx5 /controller org.fcitx.Fcitx.Controller1.Toggle >/dev/null 2>&1'")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Input Language (Fcitx5)"
                subText: "Switch English / हिन्दी typing"
            }

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: langPill.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.16))
                    : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.08) : Qt.rgba(1, 1, 1, 0.08))
                border.width: 1
                border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.18) : Qt.rgba(1, 1, 1, 0.14)
            }

            Text {
                id: langText
                anchors.centerIn: parent
                text: "हि/EN"
                color: root.fgColor
                font.family: "sans-serif"
                font.pixelSize: 10
                font.weight: Font.Medium
            }
        }

        MouseArea {
            id: ctrlPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(ctrlText.implicitWidth) + 18
            Layout.preferredWidth: Math.ceil(ctrlText.implicitWidth) + 18
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Open Kushagra Control Center"
            onClicked: root.runDetached("/usr/bin/kushagra-control-center")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Kushagra Control Center"
                subText: "Open system settings, wallpapers, Glass & Ai साथी"
            }

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: ctrlPill.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.16))
                    : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.08) : Qt.rgba(1, 1, 1, 0.08))
                border.width: 1
                border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.18) : Qt.rgba(1, 1, 1, 0.14)
            }

            Text {
                id: ctrlText
                anchors.centerIn: parent
                text: "Control"
                color: root.fgColor
                font.family: "sans-serif"
                font.pixelSize: 11
                font.weight: Font.Medium
            }
        }
    }
}
