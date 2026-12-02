import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support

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

    property string activeAppLabel: "Desktop"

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
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 &");
    }

    TaskManager.VirtualDesktopInfo {
        id: virtualDesktopInfo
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
        anchors.leftMargin: 6
        spacing: 10

        // Brand pill + KUSHAGRA wordmark (Preview 02 .brand-mark + .brand-name)
        MouseArea {
            id: brandArea
            Layout.preferredHeight: 26
            Layout.preferredWidth: brandInner.implicitWidth + 10
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.runDetached("/usr/bin/kushagra-control-center")

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: brandArea.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : "transparent"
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
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "#C5E6FF" }
                        GradientStop { position: 1.0; color: "#9A9BFF" }
                    }
                    border.width: 1
                    border.color: Qt.rgba(1, 1, 1, 0.45)

                    Text {
                        anchors.centerIn: parent
                        text: "K"
                        color: "#172442"
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Black
                    }
                }

                Text {
                    text: "KUSHAGRA"
                    color: "#F7F9FF"
                    font.family: "Inter"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.1
                }
            }

            PC3.ToolTip.visible: brandArea.containsMouse
            PC3.ToolTip.text: "Open Kushagra Control Center"
        }

        // Active application title ("Desktop" or current focused app)
        MouseArea {
            id: appArea
            Layout.preferredHeight: 24
            Layout.preferredWidth: Math.min(180, appText.implicitWidth + 14)
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.runDetached("/usr/bin/dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.display")

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: appArea.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.05)
            }

            Text {
                id: appText
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 7
                anchors.right: parent.right
                anchors.rightMargin: 7
                text: root.activeAppLabel
                color: Qt.rgba(0.97, 0.98, 1.0, 0.88)
                font.family: "Inter"
                font.pixelSize: 12
                font.weight: Font.Medium
                elide: Text.ElideRight
            }
        }

        // Subtle separator dot
        Rectangle {
            width: 3
            height: 3
            radius: 1.5
            color: Qt.rgba(1, 1, 1, 0.28)
            visible: virtualDesktopInfo.numberOfDesktops > 1
        }

        // Preview 02 Spaces 1 2 3 switcher integrated cleanly in top HUD
        RowLayout {
            id: spacesRow
            spacing: 4
            visible: virtualDesktopInfo.numberOfDesktops > 1

            Text {
                text: "SPACES"
                color: Qt.rgba(1, 1, 1, 0.52)
                font.family: "Inter"
                font.pixelSize: 9
                font.weight: Font.Bold
                font.letterSpacing: 0.9
                Layout.rightMargin: 2
            }

            Repeater {
                model: Math.min(6, Math.max(1, virtualDesktopInfo.numberOfDesktops))
                delegate: MouseArea {
                    required property int index
                    readonly property bool isCurrent: index < virtualDesktopInfo.desktopIds.length
                        && virtualDesktopInfo.desktopIds[index] === virtualDesktopInfo.currentDesktop

                    Layout.preferredWidth: 24
                    Layout.preferredHeight: 22
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.runDetached(
                        "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /KWin org.kde.KWin.setCurrentDesktop int32:" + (index + 1)
                    )

                    Rectangle {
                        anchors.fill: parent
                        radius: 7
                        color: isCurrent
                            ? Qt.rgba(1, 1, 1, 0.22)
                            : (containsMouse ? Qt.rgba(1, 1, 1, 0.12) : "transparent")
                        border.width: isCurrent ? 1 : 0
                        border.color: Qt.rgba(1, 1, 1, 0.25)
                    }

                    Text {
                        anchors.centerIn: parent
                        text: String(index + 1)
                        color: isCurrent ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.70)
                        font.family: "Inter"
                        font.pixelSize: 11
                        font.weight: isCurrent ? Font.Bold : Font.Medium
                    }
                }
            }
        }
    }
}
