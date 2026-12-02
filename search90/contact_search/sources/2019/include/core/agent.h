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

#ifndef LIB_AGENT_H
#define LIB_AGENT_H

#include <iostream>
#include <tools/vector2D.h>
#include <core/policy.h>
#include <memory>

class WorldBase;

/**
 * Represents an agent, contains its position, speed and the policy to influence its motion.
 */
class Agent {
 private:
  Vector2D position_;
  Vector2D velocity_;
  Vector2D next_velocity_;
  Vector2D goal_;

  float radius_ = 0.24f;
  float preferred_speed_ = 1.4f;
  float max_speed_ = 1.8f;
  std::shared_ptr<Policy> policy_;

  int id_;
  std::string color_;

  //Private constructor only the world should create agents
  Agent();
  friend WorldBase;
  friend std::unique_ptr<Agent> std::make_unique<Agent>(); //Spawn agents through this function in the world class
  void setID(int id); //the world sets the id
 public:


  /**
   * Ask policy for new state and update next_velocity_ accordingly
   */
  void runPolicy(WorldBase* world);

  const Vector2D& getPosition() const;
  void setPosition(const Vector2D &position);
  void setPosition(float px, float py);
  const Vector2D& getVelocity() const;
  void setVelocity(const Vector2D &velocity);
  float getPreferredSpeed() const { return preferred_speed_; };
  void setPreferredSpeed(float speed);
  float getMaximumSpeed() const { return max_speed_; };
  void setMaximumSpeed(float speed);
  const Vector2D& getGoal() const;
  void setGoal(const Vector2D &goal);
  void setGoal(float gx, float gy);
  const Vector2D& getNextVelocity() const;
  void setNextVelocity(const Vector2D &nextVelocity);
  inline float getRadius() const { return radius_; }
  void setRadius(float radius) { radius_ = radius; }

  int getID() const { return id_; }

  void setPolicy(std::shared_ptr<Policy> &policy);
  Policy* getPolicy() const;

  Vector2D ComputePreferredVelocity() const;
};

#endif //LIB_AGENT_H
