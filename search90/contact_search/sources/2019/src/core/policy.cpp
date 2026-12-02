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
#include "tools/xmlparser.h"
#include <core/policy.h>
#include <core/agent.h>
#include <core/worldBase.h>

/*std::vector<double> Policy::getParameters() const
{
    return parameters_;
}*/

std::vector<std::shared_ptr<CostFunction> > & Policy::getCostFunctions()
{
    return cost_functions_;
}

int Policy::getCostFunctionCount() const
{
    return (int)cost_functions_.size();
}

Vector2D Policy::getNewVelocity(Agent* agent, WorldBase * world)
{
	if (agent->ComputePreferredVelocity().isZero())
		return Vector2D(0, 0);

    switch (optimizationMethod_)
	{
	case OptimizationMethod::GRADIENT:
		return getNewVelocityGradient(agent, world);
	case OptimizationMethod::SAMPLING:
		return getNewVelocitySampling(agent, world, samplingParameters_);
	case OptimizationMethod::GLOBAL:
		return getNewVelocityGlobal(agent, world);
	case OptimizationMethod::ERROR:
	default:
		return Vector2D(0, 0);
	}
}

/// Computes a new velocity for an agent by following the gradient of one or more cost functions.
Vector2D Policy::getNewVelocityGradient(Agent* agent, WorldBase * world)
{
	const Vector2D& CurrentVelocity = agent->getVelocity();
	Vector2D TotalGradient(0, 0);

	// sum up the gradient of all cost functions
	for (auto& costFunction : cost_functions_)
		TotalGradient += costFunction->GetGradient(CurrentVelocity, agent, world);

	// the total gradient is an acceleration vector, so it suggests a change in velocity
	const Vector2D& NewVelocity = CurrentVelocity - TotalGradient * world->getDeltaTime();

	// clamp the velocity to a maximum speed, and return the result
	return NewVelocity.getnormalized()*clamp(NewVelocity.magnitude(), 0.f, agent->getMaximumSpeed());
}

/// Computes a new velocity for an agent by finding the global minimum of a cost function.
Vector2D Policy::getNewVelocityGlobal(Agent* agent, WorldBase * world)
{
	//std::cout << "global" << std::endl;
	
	// Note: True global optimization only works if this policy has a single cost function, 
	// because it requires a closed-form solution that has to be implemented per function.
	// If no such closed-form solution is given (or if there are multiple cost functions), we have to resort to sampling.

	if (cost_functions_.size() == 1)
		return cost_functions_[0]->GetGlobalMinimum(agent, world);

	return getNewVelocitySampling(agent, world, SamplingParameters::ApproximateGlobalOptimization());
}

/// Computes a new velocity for an agent by approaching the global minimum of a cost function via sampling.
Vector2D Policy::getNewVelocitySampling(Agent* agent, WorldBase * world, const SamplingParameters& params)
{
	//std::cout << "sampling" << std::endl;
	return CostFunction::ApproximateGlobalMinimumBySampling(agent, world, params, cost_functions_);
}

void Policy::addCostFunction(const std::shared_ptr<CostFunction>& costFunction, const CostFunctionParameters &params)
{
	costFunction->parseParameters(params);
	cost_functions_.push_back(costFunction);
}

void Policy::setOptimizationMethod(const OptimizationMethod &method)
{
	optimizationMethod_ = method;
}

void Policy::setSamplingParameters(const SamplingParameters &params)
{
	samplingParameters_ = params;
}

OptimizationMethod OptimizationMethodFromString(const std::string &method)
{
	if (method == "gradient")
		return OptimizationMethod::GRADIENT;
	if (method == "sampling")
		return OptimizationMethod::SAMPLING;
	if (method == "global")
		return OptimizationMethod::GLOBAL;
	
	return OptimizationMethod::ERROR;
}

SamplingBase SamplingBaseFromString(const std::string &method)
{
	if (method == "zero")
		return SamplingBase::ZERO;
	if (method == "current velocity") 
		return SamplingBase::CURRENT_VELOCITY;

	return SamplingBase::ERROR;
}

SamplingBaseDirection SamplingBaseDirectionFromString(const std::string &method)
{
	if (method == "unit")
		return SamplingBaseDirection::UNIT;
	if (method == "current velocity")
		return SamplingBaseDirection::CURRENT_VELOCITY;
	if (method == "preferred velocity")
		return SamplingBaseDirection::PREFERRED_VELOCITY;

	return SamplingBaseDirection::ERROR;
}

SamplingType SamplingTypeFromString(const std::string &method)
{
	if (method == "regular")
		return SamplingType::REGULAR;
	if (method == "random")
		return SamplingType::RANDOM;

	return SamplingType::ERROR;
}

SamplingRadius SamplingRadiusFromString(const std::string &method)
{
	if (method == "preferred speed")
		return SamplingRadius::PREFERRED_SPEED;
	if (method == "maximum speed")
		return SamplingRadius::MAXIMUM_SPEED;
	if (method == "maximum acceleration")
		return SamplingRadius::MAXIMUM_ACCELERATION;
	
	return SamplingRadius::ERROR;
}