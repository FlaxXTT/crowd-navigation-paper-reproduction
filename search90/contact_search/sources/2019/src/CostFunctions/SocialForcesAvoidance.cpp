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

#include <CostFunctions/SocialForcesAvoidance.h>
#include <core/agent.h>
#include <core/worldBase.h>
#include "core/costFunctionFactory.h"

#include <algorithm>
#include <iostream>
using namespace std;

Vector2D SocialForcesAvoidance::ComputeForce(const Agent* agent, const WorldBase * world)
{
	const Vector2D& AgentPos = agent->getPosition();
	Vector2D Repulsion(0, 0);
	float dt = world->getDeltaTime();

	// for the repulsive force, sum up the forces imposed by all neighbors
	const auto& neighbors = GetNeighborsOfAgent(agent, world);
	for (const PhantomAgent& other : neighbors)
	{
		const Vector2D& R = other.position - AgentPos;
		float Vb = other.realAgent->getPreferredSpeed();
		const Vector2D& eb = (other.realAgent->getGoal() - other.position).getnormalized();

		float B = 0.5f*sqrtf(pow(R.magnitude() + (R - Vb * dt*eb).magnitude(), 2) - pow(Vb*dt, 2));
		if (B == 0)
			continue;

		//Vector2D DB = (1/(2*B))*(pow(R.magnitude() + (R - Vb * dt*eb).magnitude(), 2) / (R.magnitude() * (R - Vb * dt*eb).magnitude()))*R;
		Vector2D DB = -(1 / (4 * B))*(R.magnitude() + (R - Vb * dt*eb).magnitude())*(R.getnormalized() + (R - Vb * dt*eb).getnormalized());

		Repulsion += -exp(-B / sigma) * DB / sigma;
	}

	return Repulsion;
}

void SocialForcesAvoidance::parseParameters(const CostFunctionParameters & params)
{
	range_ = 2;
	CostFunction::parseParameters(params);
	params.ReadFloat("sigma", sigma);
}

