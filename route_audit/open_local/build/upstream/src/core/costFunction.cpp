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
#include "tinyxml2.h"
#include <core/costFunction.h>
#include <core/worldBase.h>

CostFunction::CostFunction() {}
CostFunction::~CostFunction() {}

Vector2D CostFunction::GetGradient(const Vector2D& velocity, const Agent* agent, const WorldBase* world)
{
	// TODO: Implement numerical gradient?
	return Vector2D(0,0);
}

Vector2D CostFunction::GetGlobalMinimum(const Agent* agent, const WorldBase* world)
{
	// By default, we approximate the global optimum via sampling.
	return ApproximateGlobalMinimumBySampling(
		agent, world, 
		SamplingParameters::ApproximateGlobalOptimization(), 
		{ std::shared_ptr<CostFunction>(this) }
	);
}

float GetRandomNumber(float minValue, float maxValue)
{
	int range = (int)((maxValue - minValue) * 1000);
	float val = (std::rand() % range) / 1000.0f;
	return minValue + val;
}

Vector2D CostFunction::ApproximateGlobalMinimumBySampling(const Agent* agent, const WorldBase* world,
	const SamplingParameters& params, const CostFunctionList& costFunctions)
{
	// --- Compute the range in which samples will be taken.

	// compute the base of the cone, or center of the circle
	Vector2D base(0,0);
	if (params.base == SamplingBase::ZERO) base = Vector2D(0, 0);
	else if (params.base == SamplingBase::CURRENT_VELOCITY) base = agent->getVelocity();

	// compute the radius of the cone/circle
	float radius;
	if (params.radius == SamplingRadius::PREFERRED_SPEED) radius = agent->getPreferredSpeed();
	else if (params.radius == SamplingRadius::MAXIMUM_SPEED) radius = agent->getMaximumSpeed();
	else if (params.radius == SamplingRadius::MAXIMUM_ACCELERATION)
	{
		const float maxAcceleration = 0.5; // TODO: turn into a parameter?
		radius = maxAcceleration / world->getDeltaTime();
	}

	// compute the base direction (a unit vector)
	Vector2D baseDirection(1, 0);
	if (params.baseDirection == SamplingBaseDirection::UNIT) baseDirection = Vector2D(1, 0);
	else if (params.baseDirection == SamplingBaseDirection::CURRENT_VELOCITY) baseDirection = agent->getVelocity().getnormalized();
	else if (params.baseDirection == SamplingBaseDirection::PREFERRED_VELOCITY) baseDirection = agent->ComputePreferredVelocity().getnormalized();

	// compute the maximum angle to the base direction, in radians
	const double PI = 3.1415926535897;
	float maxAngle = (float)(params.angle / 360.0 * PI); // params.angle stores the full range (in deg); we want half of it (in rad)

	// --- Option 1: Random sampling

	Vector2D bestVelocity(0, 0);
	float bestCost = MaxFloat;

	if (params.type == SamplingType::RANDOM)
	{
		for (int i = 0; i < params.randomSamples; ++i)
		{
			// create a random velocity in the cone/circle
			float randomAngle = GetRandomNumber(-maxAngle, maxAngle);
			float randomLength = GetRandomNumber(0, radius);
			const Vector2D& velocity = base + rotateCounterClockwise(baseDirection, randomAngle) * randomLength;

			// compute the cost for this velocity
			float totalCost = 0;
			for (auto& costFunction : costFunctions)
				totalCost += costFunction->GetCost(velocity, agent, world);

			// check if this cost is better than the minimum so far
			if (totalCost < bestCost)
			{
				bestVelocity = velocity;
				bestCost = totalCost;
			}
		}
	}

	// --- Option 2: Regular sampling

	else if (params.type == SamplingType::REGULAR)
	{
		// compute the difference in angle and length per iteration
		const float startAngle = -maxAngle;
		const float endAngle = maxAngle;
		const float deltaAngle = (endAngle - startAngle) / (params.angle == 360 ? params.angleSamples : (params.angleSamples - 1));
		const float deltaLength = radius / params.speedSamples;

		// speed samples
		for (int s = 1; s <= params.speedSamples; ++s)
		{
			const float candidateLength = deltaLength * s;
			float candidateAngle = startAngle;

			// angle samples
			for (int a = 0; a < params.angleSamples; ++a, candidateAngle += deltaAngle)
			{
				// construct the candidate velocity
				const Vector2D& velocity = base + rotateCounterClockwise(baseDirection, candidateAngle) * candidateLength;

				// compute the cost for this velocity
				float totalCost = 0;
				for (auto& costFunction : costFunctions)
					totalCost += costFunction->GetCost(velocity, agent, world);

				// check if this cost is better than the minimum so far
				if (totalCost < bestCost)
				{
					bestVelocity = velocity;
					bestCost = totalCost;
				}
			}
		}
	}

	// --- Return the velocity with the lowest cost

	return bestVelocity;
}

const std::vector<PhantomAgent>& CostFunction::GetNeighborsOfAgent(const Agent* agent, const WorldBase* world)
{
	// try to find a previously stored list of neighbors
	const auto& agentID = agent->getID();
	auto& findIt = neighborsOfAgents.find(agentID);

	// if this list wasn't found, or if it is outdated, compute a new one, and store it for later
	if (findIt == neighborsOfAgents.end() || findIt->second.first != world->getTime())
		neighborsOfAgents[agentID] = { world->getTime(), world->getNeighboursOfAgent(agentID, range_) };

	// return the (newly?) stored list of neighbors
	return neighborsOfAgents[agentID].second;
}

void CostFunction::parseParameters(const CostFunctionParameters & params)
{
	params.ReadFloat("coeff", coefficient_);
	params.ReadFloat("range", range_);
}

// Solves a quadratic equation of the form ax^2 + bx + c = 0.
// Returns the number of solutions, and possibly fills in answer1 and answer2 depending on the number of solutions.
int CostFunction::SolveQuadraticEquation(float a, float b, float c, float& answer1, float& answer2) const
{
	const float D = b * b - 4 * a*c;
	if (D < 0)
		return 0;
	if (D == 0)
	{
		answer1 = -b / 2 * a;
		return 1;
	}
	else
	{
		const float minusBdiv2A = -b / (2 * a);
		const float sqrtDdiv2A = sqrt(D) / (2 * a);
		answer1 = minusBdiv2A + sqrtDdiv2A;
		answer2 = minusBdiv2A - sqrtDdiv2A;
		return 2;
	}
}

float CostFunction::ComputeTimeToCollision(
	const float radius1, const Vector2D& position1, const Vector2D& velocity1,
	const float radius2, const Vector2D& position2, const Vector2D& velocity2) const
{
	const Vector2D PDiff(position1 - position2);
	const float Radii = radius1 + radius2;
	const float RadiiSq = Radii * Radii;

	// is there already a collision now?
	if (PDiff.sqrMagnitude() <= RadiiSq)
		return 0;
	
	const Vector2D VDiff(velocity1 - velocity2);

	// To find out at what time the two moving disks first intersect, we must solve the following equation:
	//      dist(p1 + v1*t, p2 + v2*t) = r1 + r2
	// =>   || PDiff + VDiff*t || = Radii
	// =>   || PDiff + VDiff*t ||^2 = Radii^2
	// =>   V.x^2*t^2 + 2*P.x*V.x*t + P.x^2 + (same for .y) = R^2
	// =>   (V.x*V.x + V.y*V.y) * t^2 + 2*(P.x*V.x + P.y*V.y) * t + (P.x*P.x + P.y*P.y) = R^2
	// =>   (V.V)*t^2 + 2*(P.)*t + (P.P) = R^2
	const float a = VDiff.dot(VDiff);
	const float b = 2 * PDiff.dot(VDiff);
	const float c = PDiff.dot(PDiff) - RadiiSq;

	float t1 = MaxFloat, t2 = MaxFloat;
	const int nrSolutions = SolveQuadraticEquation(a, b, c, t1, t2);

	// ignore solutions that lie in the past
	if (t1 < 0) t1 = MaxFloat;
	if (t2 < 0) t2 = MaxFloat;

	// choose the solution that occurs first; could be MaxDouble if there are no solutions
	return std::min(t1, t2);
}

float CostFunction::ComputeTimeToFirstCollision(const float radius, const Vector2D& position, const Vector2D& velocity, 
	const NeighborList& neighbors, bool ignoreCurrentCollisions) const
{
	float minTTC = MaxFloat;

	for (const auto& neighbor : neighbors)
	{
		float ttc = ComputeTimeToCollision(radius, position, velocity, neighbor.realAgent->getRadius(), neighbor.position, neighbor.velocity);
		
		// ignore current collisions?
		if (ignoreCurrentCollisions && ttc == 0)
			continue;

		if (ttc < minTTC)
			minTTC = ttc;
	}

	return minTTC;
}

std::pair<float, float> CostFunction::ComputeTimeAndDistanceToClosestApproach(
	const float radius1, const Vector2D& position1, const Vector2D& velocity1,
	const float radius2, const Vector2D& position2, const Vector2D& velocity2) const
{
	const Vector2D dp(position2 - position1);
	const Vector2D dv(velocity2 - velocity1);

	// Source: Dutra et al, "Gradient-based steering for vision-based crowd simulation algorithms", 2016.
	float ttca = (dv.sqrMagnitude() == 0 ? 0 : -dp.dot(dv) / dv.sqrMagnitude());
	float dca = (dp + dv * ttca).magnitude() - radius1 - radius2;

	return { ttca, dca };
}