Vector2D CostFunction::ApproximateGlobalMinimumBySampling(Agent* agent, const WorldBase* world,
	const SamplingParameters& params, const CostFunctionList& costFunctions)
{
	// --- Compute the range in which samples will be taken.

	// compute the base of the cone, or center of the circle
	Vector2D base(0,0);
	if (params.base == SamplingParameters::Base::ZERO) base = Vector2D(0, 0);
	else if (params.base == SamplingParameters::Base::CURRENT_VELOCITY) base = agent->getVelocity();

	// compute the radius of the cone/circle
	float radius;
	if (params.radius == SamplingParameters::Radius::PREFERRED_SPEED) radius = agent->getPreferredSpeed();
	else if (params.radius == SamplingParameters::Radius::MAXIMUM_SPEED) radius = agent->getMaximumSpeed();
	else if (params.radius == SamplingParameters::Radius::MAXIMUM_ACCELERATION) 
		radius = std::min(2.0f*agent->getMaximumSpeed(), agent->getMaximumAcceleration() * world->GetDeltaTime());

	// compute the base direction (a unit vector)
	Vector2D baseDirection(1, 0);
	if (params.baseDirection == SamplingParameters::BaseDirection::UNIT) baseDirection = Vector2D(1, 0);
	else if (params.baseDirection == SamplingParameters::BaseDirection::CURRENT_VELOCITY) baseDirection = agent->getVelocity().getnormalized();
	else if (params.baseDirection == SamplingParameters::BaseDirection::PREFERRED_VELOCITY) baseDirection = agent->getPreferredVelocity().getnormalized();

	// compute the maximum angle to the base direction, in radians
	float maxAngle = (float)(params.angle / 360.0 * PI); // params.angle stores the full range (in deg); we want half of it (in rad)

	// --- Option 1: Random sampling

	Vector2D bestVelocity(0, 0);
	float bestCost = MaxFloat;

	if (params.type == SamplingParameters::Type::RANDOM)
	{
		for (int i = 0; i < params.randomSamples; ++i)
		{
			// create a random velocity in the cone/circle
			float randomAngle = agent->ComputeRandomNumber(-maxAngle, maxAngle);
			float randomLength = agent->ComputeRandomNumber(0, radius);
			const Vector2D& velocity = base + rotateCounterClockwise(baseDirection, randomAngle) * randomLength;

			// compute the cost for this velocity
			float totalCost = 0;
			for (auto& costFunction : costFunctions)
				totalCost += costFunction.second * costFunction.first->GetCost(velocity, agent, world);

			// check if this cost is better than the minimum so far
			if (totalCost < bestCost)
			{
				bestVelocity = velocity;
				bestCost = totalCost;
			}
		}
	}

	// --- Option 2: Regular sampling

	else if (params.type == SamplingParameters::Type::REGULAR)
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
					totalCost += costFunction.second * costFunction.first->GetCost(velocity, agent, world);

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

int CostFunction::SolveQuadraticEquation(float a, float b, float c, float& answer1, float& answer2) const
{
	const float D = b * b - 4 * a*c;
	if (D < 0)
		return 0;
	if (D == 0)
	{
		answer1 = -b / (2 * a);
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
	const Vector2D& position1, const Vector2D& velocity1, const float radius1,
	const Vector2D& position2, const Vector2D& velocity2, const float radius2) const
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
	if (a == 0) return MaxFloat;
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

float CostFunction::ComputeTimeToFirstCollision(const Vector2D& position, const Vector2D& velocity, const float radius,
	const NeighborList& neighbors, bool ignoreCurrentCollisions) const
{
	float minTTC = MaxFloat;

	// check neighboring agents
	for (const auto& neighborAgent : neighbors.first)
	{
		const Vector2D separation=position-neighborAgent.position;
        const float radii=radius+neighborAgent.realAgent->getRadius();
        if(separation.sqrMagnitude()<=radii*radii && separation.dot(velocity-neighborAgent.velocity)>0)
            continue;
        float ttc = ComputeTimeToCollision(position, velocity, radius, neighborAgent.position, neighborAgent.velocity, neighborAgent.realAgent->getRadius());
		
		// ignore current collisions?
		if (ignoreCurrentCollisions && ttc == 0)
			continue;

		if (ttc < minTTC)
			minTTC = ttc;
	}

	// check neighboring obstacles
	for (const auto& neighboringObstacle : neighbors.second)
	{
		float ttc = ComputeTimeToCollision_LineSegment(position, velocity, radius, neighboringObstacle);

		// ignore current collisions?
		if (ignoreCurrentCollisions && ttc == 0)
			continue;

		if (ttc < minTTC)
			minTTC = ttc;
	}

	return minTTC;
}

float CostFunction::ComputeTimeToCollision_LineSegment(const Vector2D& position, const Vector2D& velocity, const float radius, const LineSegment2D& lineSegment) const
{
	// compute TTC for the first endpoint
	float timeToEndpoint1 = ComputeTimeToCollision(position, velocity, radius, lineSegment.first, Vector2D(0,0), 0);
	if (timeToEndpoint1 == 0)
		return 0;

	// if the line segment is actually a point, return the only TTC we've computed
	if (lineSegment.first == lineSegment.second)
		return timeToEndpoint1;

	// compute TTC for the second endpoint
	float timeToEndpoint2 = ComputeTimeToCollision(position, velocity, radius, lineSegment.second, Vector2D(0, 0), 0);
	if (timeToEndpoint2 == 0)
		return 0;

	// compute TTC for the interior of the segment
	float timeToInterior = ComputeTimeToCollision_LineSegmentInterior(position, velocity, radius, lineSegment);

	// return the smallest of those three
	return std::min(std::min(timeToEndpoint1, timeToEndpoint2), timeToInterior);
}

float CostFunction::ComputeTimeToCollision_LineSegmentInterior(const Vector2D& position, const Vector2D& velocity, const float radius, const LineSegment2D& lineSegment) const
{
	// Check if the disk is already colliding with the line segment right now
	if (distanceToLine(position, lineSegment.first, lineSegment.second, true) <= radius)
		return 0;

	// Compute the intersection of the disk's future trajectory and the line segment, ignoring the disk's radius for now (we will correct this later)
	Vector2D intersection;
	bool intersects = getLineIntersection(position, position + velocity, lineSegment.first, lineSegment.second, intersection);
	// - check if there is no intersection at all
	if (!intersects)
		return MaxFloat;
	// - check if the intersection point lies behind the agent
	if (velocity.dot(intersection - position) < 0)
		return MaxFloat;
	// - check if the intersection point actually lies on the segment
	bool pointIsOnSegment;
	nearestPointOnLine(intersection, lineSegment.first, lineSegment.second, false, &pointIsOnSegment);
	if (!pointIsOnSegment)
		return MaxFloat;

	// Compute the time after which this intersection will occur
	float speed = velocity.magnitude();
	float timeToCollision = (intersection - position).magnitude() / speed;

	// We now know when a *point* agent would hit the line segment, but a *disk* agent will hit it sooner.
	// Apply a correction for this:
	float lineAngle = angle(velocity, lineSegment.second - lineSegment.first);
	float distanceToSubtract = radius / sinf(lineAngle);
	float timeToSubtract = distanceToSubtract / speed;

	return std::max(0.0f, timeToCollision - timeToSubtract);
}

float VanToll::GetCost(const Vector2D& velocity, Agent* agent, const WorldBase * world) const
{
	const Vector2D& currentPos = agent->getPosition();
	const Vector2D& currentVel = agent->getVelocity();
	const Vector2D& prefVel = agent->getPreferredVelocity();
	const float prefSpeed = prefVel.magnitude();
	const float speed = velocity.magnitude();

	// compute the time to collision
	const float candidateTTC = ComputeTimeToFirstCollision(currentPos, velocity, agent->getRadius(), agent->getNeighborSubsetInRange(range_), false);

	// compute the distance to collision, bounded by the viewing distance
	float distanceToCollision = (candidateTTC == MaxFloat ? MaxFloat : candidateTTC * speed);
	if (distanceToCollision > max_distance)
		distanceToCollision = max_distance;

	const float distanceToCollisionFrac = (max_distance - distanceToCollision) / max_distance;

	const float deviationFromPreferredAngle = angle(velocity, prefVel);
	const float deviationFromPreferredSpeed = abs(speed - prefSpeed) / prefSpeed;
	const float deviationFromCurrentAngle = angle(velocity, currentVel);

	// The cost of this velocity is a weighted sum of various factors
	const float Weight_DistanceToCollision = 1;
	const float Weight_DeviationFromPreferredAngle = 1;
	const float Weight_DeviationFromPreferredSpeed = 1;
	const float Weight_DeviationFromCurrentAngle = 1;

	const float candidateCost =
		Weight_DistanceToCollision * (max_distance - distanceToCollision) +
		Weight_DeviationFromPreferredAngle * deviationFromPreferredAngle +
		Weight_DeviationFromPreferredSpeed * deviationFromPreferredSpeed +
		Weight_DeviationFromCurrentAngle * deviationFromCurrentAngle;

	return candidateCost;
}
