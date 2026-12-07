/*
 * SPDX-FileCopyrightText: 2026 Kushagra OS Authors
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#pragma once

#include <KDecoration3/Decoration>
#include <KDecoration3/DecorationThemeProvider>

#include <QColor>
#include <QFont>
#include <QRectF>
#include <QVariantList>

#include <memory>

namespace KDecoration3
{
class DecorationButtonGroup;
class DecorationShadow;
}

namespace Kushagra
{

class Decoration : public KDecoration3::Decoration
{
    Q_OBJECT

public:
    explicit Decoration(QObject *parent, const QVariantList &args);
    ~Decoration() override;

    bool init() override;
    void paint(QPainter *painter, const QRectF &repaintArea) override;

    bool isLightScheme() const;
    QColor surfaceColor() const;
    QColor foregroundColor() const;
    QColor outlineColor() const;

private Q_SLOTS:
    void reconfigure();
    void recalculateGeometry();
    void updateTitleBar();
    void updateButtonsGeometry();
    void updateButtonsGeometryDelayed();
    void updateShadow();

private:
    qreal titleBarHeightForScale(qreal scale) const;
    qreal sideBorderSizeForScale(qreal scale) const;
    QFont resolvedTitleFont() const;
    QRectF captionRect() const;
    void createButtons();

    KDecoration3::DecorationButtonGroup *m_leftButtons = nullptr;
    KDecoration3::DecorationButtonGroup *m_rightButtons = nullptr;
    QColor m_schemeBgActive;
    QColor m_schemeBgInactive;
    QColor m_schemeFgActive;
    QColor m_schemeFgInactive;
    bool m_schemeIsLight = true;
    bool m_hasSchemeColors = false;
    bool m_highContrast = false;
    bool m_updatingButtons = false;
};

class ThemeProvider : public KDecoration3::DecorationThemeProvider
{
    Q_OBJECT

public:
    explicit ThemeProvider(QObject *parent = nullptr, const QVariantList &args = {});
    ~ThemeProvider() override;

    QList<KDecoration3::DecorationThemeMetaData> themes() const override;
};

} // namespace Kushagra
