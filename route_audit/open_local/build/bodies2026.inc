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
	// =>   (V.V)*t^2 + 2*(P.V)*t + (P.P) = R^2
	const float a = VDiff.dot(VDiff);
	const float b = 2 * PDiff.dot(VDiff);
	const float c = PDiff.dot(PDiff) - RadiiSq;

	float t1 = MaxFloat, t2 = MaxFloat;
	const int nrSolutions = SolveQuadraticEquation(a, b, c, t1, t2);

	// ignore solutions that lie in the past
	if (t1 < 0) t1 = MaxFloat;
	if (t2 < 0) t2 = MaxFloat;

	// choose the solution that occurs first; could be MaxFloat if there are no solutions
	return std::min(t1, t2);
}

float CostFunction::ComputeTimeToFirstCollision(const Vector2D& position, const Vector2D& velocity, const float radius,
	const NeighborList& neighbors, const float maximumDistance, bool ignoreCurrentCollisions) const
{
	float minTTC = MaxFloat;
	const float maxDistSquared = maximumDistance * maximumDistance;

	// check neighboring agents
	for (const auto& neighborAgent : neighbors.first)
	{
		if (neighborAgent.GetDistanceSquared() > maxDistSquared)
			continue;

		float ttc = ComputeTimeToCollision(position, velocity, radius, neighborAgent.GetPosition(), neighborAgent.GetVelocity(), neighborAgent.realAgent->getRadius());
		
		// ignore current collisions?
		if (ignoreCurrentCollisions && ttc == 0)
			continue;

		if (ttc < minTTC)
			minTTC = ttc;
	}

	// check neighboring obstacles
	for (const auto& neighboringObstacle : neighbors.second)
	{
		if (distanceToLineSquared(position, neighboringObstacle.first, neighboringObstacle.second, true) > maxDistSquared)
			continue;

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
	if (distanceToLineSquared(position, lineSegment.first, lineSegment.second, true) <= radius*radius)
		return 0;

	// Displace the segment by the agent's radius. We already know in which direction, because obstacle boundaries are oriented!
	Vector2D dir(lineSegment.second - lineSegment.first);
	const Vector2D& shift = Vector2D(dir.y, -dir.x).getnormalized() * radius;
	const Vector2D& L1_displaced = lineSegment.first + shift;
	const Vector2D& L2_displaced = lineSegment.second + shift;

	Vector2D intersection;
	bool intersects = getLineIntersection(position, position + velocity, L1_displaced, L2_displaced, intersection);
	// - check if there is no intersection at all
	if (!intersects)
		return MaxFloat;
	// - check if the intersection point lies behind the agent
	if (velocity.dot(intersection - position) < 0)
		return MaxFloat;
	// - check if the intersection point actually lies on the segment
	float segmentFraction = (intersection - L1_displaced).dot(dir) / dir.sqrMagnitude();
	if (segmentFraction < 0 || segmentFraction > 1)
		return MaxFloat;

	// Compute the time after which this intersection will occur
	return sqrtf((intersection - position).sqrMagnitude() / velocity.sqrMagnitude());
}

float VanToll::GetCost(const Vector2D& velocity, Agent* agent, const WorldBase * world) const
{
	const Vector2D& currentPos = agent->getPosition();
	const Vector2D& currentVel = agent->getVelocity();
	const Vector2D& prefVel = agent->getPreferredVelocity();
	const float prefSpeed = prefVel.magnitude();
	const float speed = velocity.magnitude();

	// compute the time to collision
	const float candidateTTC = ComputeTimeToFirstCollision(currentPos, velocity, agent->getRadius(), agent->getNeighbors(), range_, false);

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
