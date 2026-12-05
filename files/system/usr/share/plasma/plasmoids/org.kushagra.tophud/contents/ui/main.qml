import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.private.mpris as Mpris

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: hudRow.implicitWidth + 12
    Layout.preferredWidth: hudRow.implicitWidth + 16
    Layout.maximumWidth: hudRow.implicitWidth + 24

    readonly property var abstractRoles: TaskManager.AbstractTasksModel
    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    property string activeAppLabel: "Desktop"
    property int cmdSeq: 0

    Mpris.Mpris2Model {
        id: mprisModel
    }
    readonly property var activePlayer: mprisModel.currentPlayer
    readonly property bool hasMedia: activePlayer !== null
        && activePlayer.playbackStatus !== Mpris.PlaybackStatus.Stopped
        && String(activePlayer.track || "").trim().length > 0
    readonly property bool isPlayingMedia: activePlayer !== null
        && activePlayer.playbackStatus === Mpris.PlaybackStatus.Playing

    function refreshActiveApp() {
        const idx = tasksModel.activeTask;
        if (idx && idx.valid && tasksModel.data(idx, abstractRoles.IsActive)) {
            const appName = tasksModel.data(idx, abstractRoles.AppName) || tasksModel.data(idx, Qt.DisplayRole) || "";
            if (appName && String(appName).trim().length > 0) {
                root.activeAppLabel = String(appName).trim();
                return;
            }
        }
        root.activeAppLabel = "Desktop";
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.TasksModel {
        id: tasksModel
        sortMode: TaskManager.TasksModel.SortLastActivated
        groupMode: TaskManager.TasksModel.GroupDisabled
        activity: activityInfo.currentActivity
        filterByActivity: true
        filterMinimized: true
        onActiveTaskChanged: root.refreshActiveApp()
        onDataChanged: root.refreshActiveApp()
        onCountChanged: root.refreshActiveApp()
        Component.onCompleted: {
            if (tasksModel.hasOwnProperty("filterByCurrentVirtualDesktop")) {
                tasksModel.filterByCurrentVirtualDesktop = true;
            }
            root.refreshActiveApp();
        }
    }

    RowLayout {
        id: hudRow
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: 4
        spacing: 10

        // Brand pill + KUSHAGRA wordmark (Preview 02 .brand-mark + .brand-name)
        MouseArea {
            id: brandArea
            Layout.preferredHeight: 26
            Layout.preferredWidth: brandInner.implicitWidth + 10
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Open Kushagra Control Center"
            onClicked: root.runDetached("/usr/bin/kushagra-control-center")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Kushagra Control Center"
                subText: "Open UI Mode, Glass, Ai साथी & System Health"
            }

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: brandArea.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.10) : Qt.rgba(1, 1, 1, 0.12))
                    : "transparent"
            }

            RowLayout {
                id: brandInner
                anchors.centerIn: parent
                spacing: 8

                Rectangle {
                    width: 20
                    height: 20
                    radius: 7
                    gradient: Gradient {
                        orientation: Gradient.Vertical
                        GradientStop { position: 0.0; color: "#C5E6FF" }
                        GradientStop { position: 1.0; color: "#9A9BFF" }
                    }

                    // Use read-only TextEdit so Panel Colorizer foreground walk keeps #172442 contrast
                    TextEdit {
                        anchors.centerIn: parent
                        readOnly: true
                        enabled: false
                        selectByMouse: false
                        activeFocusOnPress: false
                        text: "K"
                        color: "#172442"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Black
                    }
                }

                Text {
                    text: "KUSHAGRA"
                    color: root.fgColor
                    font.family: "Inter"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.1
                }
            }
        }

        // Active application title ("Desktop" or current focused app; no forced Inter override for Indic titles)
        MouseArea {
            id: appArea
            Layout.preferredHeight: 24
            Layout.preferredWidth: Math.min(200, appText.implicitWidth + 14)
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Active application: " + root.activeAppLabel + ". Open Desktop Overview"
            onClicked: {
                root.cmdSeq = (root.cmdSeq + 1) % 100000;
                execSource.connectSource("sh -c '/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:Overview || /usr/bin/dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.toggleDisplay' >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
            }

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: root.activeAppLabel
                subText: "Click to open Desktop Overview"
            }

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: appArea.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.14))
                    : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.06) : Qt.rgba(1, 1, 1, 0.06))
            }

            Text {
                id: appText
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 7
                anchors.right: parent.right
                anchors.rightMargin: 7
                text: root.activeAppLabel
                color: root.fgColor
                opacity: 0.90
                font.pixelSize: 12
                font.weight: Font.Medium
                elide: Text.ElideRight
            }
        }

        // Compact MPRIS Now Playing pill (only visible when media is loaded/playing)
        Rectangle {
            id: mediaPill
            visible: root.hasMedia
            Layout.preferredHeight: 24
            Layout.preferredWidth: Math.min(210, mediaRow.implicitWidth + 14)
            radius: 7
            color: mediaPlayArea.containsMouse
                ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.14))
                : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.06) : Qt.rgba(1, 1, 1, 0.06))

            RowLayout {
                id: mediaRow
                anchors.fill: parent
                anchors.leftMargin: 7
                anchors.rightMargin: 7
                spacing: 6

                MouseArea {
                    id: mediaPlayArea
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: (root.isPlayingMedia ? "Pause " : "Play ") + (root.activePlayer ? (root.activePlayer.track || "Media") : "Media")
                    onClicked: {
                        if (root.activePlayer && root.activePlayer.canControl) {
                            root.activePlayer.PlayPause();
                        }
                    }

                    PlasmaCore.ToolTipArea {
                        anchors.fill: parent
                        z: -1
                        mainText: root.activePlayer ? (root.activePlayer.track || "Media") : "Media"
                        subText: (root.activePlayer && root.activePlayer.artist ? (root.activePlayer.artist + " · ") : "")
                            + (root.isPlayingMedia ? "Click to Pause" : "Click to Play")
                    }

                    RowLayout {
                        anchors.fill: parent
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 12
                            Layout.preferredHeight: 12
                            source: root.isPlayingMedia ? "media-playback-pause" : "media-playback-start"
                            isMask: true
                            color: root.lightSurface ? "#1D4ED8" : "#34D399"
                        }
                        Text {
                            Layout.fillWidth: true
                            Layout.maximumWidth: 150
                            text: root.activePlayer ? (root.activePlayer.track || "") : ""
                            color: root.fgColor
                            opacity: 0.90
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                        }
                    }
                }

                MouseArea {
                    id: mediaNextArea
                    visible: root.activePlayer !== null && root.activePlayer.canGoNext
                    Layout.preferredWidth: 16
                    Layout.fillHeight: true
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Next media track"
                    onClicked: {
                        if (root.activePlayer && root.activePlayer.canGoNext) {
                            root.activePlayer.Next();
                        }
                    }

                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 12
                        height: 12
                        source: "media-skip-forward"
                        isMask: true
                        color: root.fgColor
                        opacity: mediaNextArea.containsMouse ? 1.0 : 0.72
                    }
                }
            }
        }
    }
}
