/*
 * SPDX-FileCopyrightText: 2026 Kushagra OS Authors
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#pragma once

#include <KDecoration3/DecorationButton>

#include <QMarginsF>
#include <QVariantList>

class QPainter;
class QTimer;

namespace KDecoration3
{
class Decoration;
}

namespace Kushagra
{

class Decoration;

class Button : public KDecoration3::DecorationButton
{
    Q_OBJECT

public:
    explicit Button(KDecoration3::DecorationButtonType type,
                    Decoration *decoration,
                    QObject *parent = nullptr);
    explicit Button(QObject *parent, const QVariantList &args);
    ~Button() override;

    static Button *create(KDecoration3::DecorationButtonType type,
                          KDecoration3::Decoration *decoration,
                          QObject *parent);

    QSizeF preferredSize() const;
    void setPadding(const QMarginsF &padding);
    QMarginsF padding() const;

    void paint(QPainter *painter, const QRectF &repaintArea) override;

protected:
    void hoverEnterEvent(QHoverEvent *event) override;
    void hoverLeaveEvent(QHoverEvent *event) override;
    void mousePressEvent(QMouseEvent *event) override;
    void mouseReleaseEvent(QMouseEvent *event) override;

private:
    void drawPillCapsule(QPainter *painter,
                         const QRectF &capsuleRect,
                         const QColor &fg,
                         bool isLight) const;
    void drawGlyph(QPainter *painter,
                   const QRectF &capsuleRect,
                   const QColor &fg,
                   qreal scale) const;

    QMarginsF m_padding;
    QTimer *m_longPressTimer = nullptr;
    bool m_snapHintActive = false;
};

} // namespace Kushagra
