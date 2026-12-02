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


#ifndef LIB_VANTOLL_H
#define LIB_VANTOLL_H

#include <core/costFunction.h>
#include <string>

/*
 * A custom cost function by Wouter van Toll, also used in the paper "Connecting Global and Local Agent Navigation via Topology" (2019).
 */
class VanToll : public CostFunction
{
private:
	float maxDistance;

public:
	VanToll() : CostFunction() {}
	virtual ~VanToll() {}
	const static std::string GetName() { return "VanToll"; }

	virtual float GetCost(const Vector2D& velocity, const Agent* agent, const WorldBase * world); 
	void parseParameters(const CostFunctionParameters & params) override;
};

#endif //LIB_VANTOLL_H
