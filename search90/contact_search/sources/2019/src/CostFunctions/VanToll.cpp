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

#include <CostFunctions/VanToll.h>
#include <core/worldBase.h>
#include <core/agent.h>
#include "core/costFunctionFactory.h"

using namespace std;

float VanToll::GetCost(const Vector2D& velocity, const Agent* agent, const WorldBase * world)
{
	const Vector2D& currentPos = agent->getPosition();
	const Vector2D& currentVel = agent->getVelocity();
	const Vector2D& prefVel = agent->ComputePreferredVelocity();
	const float prefSpeed = prefVel.magnitude();
	const float speed = velocity.magnitude();

	// compute the time to collision
	const float candidateTTC = ComputeTimeToFirstCollision(agent->getRadius(), currentPos, velocity, GetNeighborsOfAgent(agent, world), false);

	// compute the distance to collision, bounded by the viewing distance
	float distanceToCollision = (candidateTTC == MaxFloat ? MaxFloat : candidateTTC * speed);
	if (distanceToCollision > maxDistance)
		distanceToCollision = maxDistance;

	const float distanceToCollisionFrac = (maxDistance - distanceToCollision) / maxDistance;

	const float deviationFromPreferredAngle = angle(velocity, prefVel);
	const float deviationFromPreferredSpeed = abs(speed - prefSpeed) / prefSpeed;
	const float deviationFromCurrentAngle = angle(velocity, currentVel);

	// The cost of this velocity is a weighted sum of various factors
	const float Weight_DistanceToCollision = 1;
	const float Weight_DeviationFromPreferredAngle = 1;
	const float Weight_DeviationFromPreferredSpeed = 1;
	const float Weight_DeviationFromCurrentAngle = 1;

	const float candidateCost =
		Weight_DistanceToCollision * (maxDistance - distanceToCollision) +
		Weight_DeviationFromPreferredAngle * deviationFromPreferredAngle +
		Weight_DeviationFromPreferredSpeed * deviationFromPreferredSpeed +
		Weight_DeviationFromCurrentAngle * deviationFromCurrentAngle;

	return candidateCost;
}

void VanToll::parseParameters(const CostFunctionParameters & params)
{
	maxDistance = 8;
	CostFunction::parseParameters(params);
	params.ReadFloat("max_distance", maxDistance);
}