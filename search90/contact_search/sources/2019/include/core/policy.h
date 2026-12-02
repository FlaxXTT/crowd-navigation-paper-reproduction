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

#ifndef LIB_POLICY_H
#define LIB_POLICY_H

#include "tinyxml2.h"
#include <core/costFunction.h>
#include <tools/vector2D.h>
#include <vector>
#include <memory>
#include <string>

class WorldBase;
class Agent;

enum class OptimizationMethod { GRADIENT, SAMPLING, GLOBAL, ERROR = -1 };
OptimizationMethod OptimizationMethodFromString(const std::string &method);
//std::string MethodToString(const OptimizationMethod &method);

enum class SamplingBase { ZERO, CURRENT_VELOCITY, ERROR = -1 };
SamplingBase SamplingBaseFromString(const std::string &method);

enum class SamplingBaseDirection {UNIT, CURRENT_VELOCITY, PREFERRED_VELOCITY, ERROR = -1 };
SamplingBaseDirection SamplingBaseDirectionFromString(const std::string &method);

enum class SamplingType { REGULAR, RANDOM, ERROR = -1 };
SamplingType SamplingTypeFromString(const std::string &method);

enum class SamplingRadius{ PREFERRED_SPEED, MAXIMUM_SPEED, MAXIMUM_ACCELERATION, ERROR = -1 };
SamplingRadius SamplingRadiusFromString(const std::string &method);

struct SamplingParameters
{
	float angle = 180;
	SamplingBase base = SamplingBase::ZERO;
	SamplingBaseDirection baseDirection = SamplingBaseDirection::CURRENT_VELOCITY;
	SamplingRadius radius = SamplingRadius::PREFERRED_SPEED;
	SamplingType type = SamplingType::REGULAR;
	int speedSamples = 4;
	int angleSamples = 11;
	int randomSamples = 100;

	/// Returns a SamplingParameters object with the default settings for approximating global optimization.
	static SamplingParameters ApproximateGlobalOptimization()
	{
		SamplingParameters params;
		params.type = SamplingType::REGULAR;
		params.angle = 360;
		params.angleSamples = 36;
		params.speedSamples = 5;
		params.base = SamplingBase::ZERO;
		params.baseDirection = SamplingBaseDirection::UNIT;
		params.radius = SamplingRadius::MAXIMUM_SPEED;
		return params;
	}
};

class Policy {
 private:
	 CostFunctionList cost_functions_;
	//std::vector<double> parameters_;
	OptimizationMethod optimizationMethod_ = OptimizationMethod::GRADIENT;
	SamplingParameters samplingParameters_;

 public:
  Vector2D getNewVelocity(Agent* agent, WorldBase * world);
  Vector2D getNewVelocityGradient(Agent* agent, WorldBase * world);
  Vector2D getNewVelocityGlobal(Agent* agent, WorldBase * world);
  Vector2D getNewVelocitySampling(Agent* agent, WorldBase * world, const SamplingParameters& params);

  void addCostFunction(const std::shared_ptr<CostFunction>& costFunction, const CostFunctionParameters &params);

  //std::vector<double> getParameters() const;
  std::vector<std::shared_ptr<CostFunction> > & getCostFunctions();
  int getCostFunctionCount() const;

  void setOptimizationMethod(const OptimizationMethod &method);
  void setSamplingParameters(const SamplingParameters &params);
};


#endif //LIB_POLICY_H
