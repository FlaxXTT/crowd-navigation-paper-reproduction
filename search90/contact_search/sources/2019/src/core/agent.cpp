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

#include <core/agent.h>

Agent::Agent():
    position_(0.0, 0.0),
    velocity_(0.0, 0.0),
    next_velocity_(0.0, 0.0),
    goal_(0.0, 0.0)
{

}

void Agent::runPolicy(WorldBase* world) {
  next_velocity_ = policy_->getNewVelocity(this, world);
}

const Vector2D& Agent::getPosition() const
{
    return position_;
}

void Agent::setPosition(const Vector2D &position)
{
    position_ = position;
}

void Agent::setPosition(float px, float py)
{
    position_.set(px, py);
}

const Vector2D& Agent::getVelocity() const
{
    return velocity_;
}

void Agent::setVelocity(const Vector2D &velocity)
{
    velocity_ = velocity;
}

const Vector2D& Agent::getGoal() const
{
    return goal_;
}

void Agent::setGoal(const Vector2D &goal)
{
    goal_ = goal;
}

void Agent::setGoal(float gx, float gy)
{
    goal_.set(gx, gy);
}

const Vector2D& Agent::getNextVelocity() const
{
  return next_velocity_;
}

void Agent::setNextVelocity(const Vector2D &nextVelocity)
{
  next_velocity_ = nextVelocity;
}

void Agent::setPreferredSpeed(float speed) {
    preferred_speed_ = speed;
}

void Agent::setMaximumSpeed(float speed) {
    max_speed_ = speed;
}



void Agent::setID(int id) {
    id_ = id;
}

void Agent::setPolicy(std::shared_ptr<Policy> &policy) {
    policy_ = policy;
}

Policy* Agent::getPolicy() const
{
    return policy_.get();
}

Vector2D Agent::ComputePreferredVelocity() const
{
	const Vector2D toGoal(goal_ - position_);

	if (toGoal.sqrMagnitude() < radius_ * radius_)
		return Vector2D(0, 0);

	return toGoal.getnormalized() * preferred_speed_;
}