/* Crowd Simulator Engine
** Copyright(C) 2018 - Inria Rennes - Rainbow - Julien Pettre
**
** This program is free software; you can redistribute it and/or
** modify it under the terms of the GNU General Public License
** as published by the Free Software Foundation; either version 3
** of the License, or (at your option) any later version.
**
** This program is distributed in the hope that it will be useful,
** but WITHOUT ANY WARRANTY; without even the implied warranty of
** MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.See the
** GNU General Public License for more details.
**
** You should have received a copy of the GNU General Public License
** along with this program.If not, see < https://www.gnu.org/licenses/>.
**
** Authors: Axel Lopez Gandia, Javad Amirian, Florian Berton,
**	Julien Legros, Lucas Pelerin, Beatriz Cabrero Daniel, Fabien Grzeskowiak,
**	Alicia Nicás Miquel, Alexandre Bonneau, Wouter Van toll, Benjamin Niay.
**
**	Contact : crowd_group@inria.fr
*/


#include "tools/vector2D.h"


Vector2D operator-(Vector2D lhs, Vector2D rhs) {
	return Vector2D(lhs.x() - rhs.x(), lhs.y() - rhs.y());
}
Vector2D operator+(Vector2D lhs, Vector2D rhs) {
    return Vector2D(lhs.x() + rhs.x(), lhs.y() + rhs.y());
}
Vector2D operator*(float lhs, Vector2D rhs) {
    return Vector2D(rhs.x() * lhs, rhs.y() * lhs);
}
Vector2D operator*(Vector2D lhs, float rhs) {
	return rhs * lhs;
}
Vector2D operator/(Vector2D lhs, float rhs) {
	return (1.f / rhs) * lhs;
}
double norm(Vector2D x)
{
    double sum2 = x.x() * x.x() + x.y() * x.y();
    return sqrt(sum2);
}

Vector2D operator-(Vector2D lhs)
{
    return Vector2D(-lhs.x(), -lhs.y());
}
