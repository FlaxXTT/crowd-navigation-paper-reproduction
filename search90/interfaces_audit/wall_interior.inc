    // Intersect the moving center with the rectangular interior of the segment's
    // radius-r capsule. The caller separately tests the two circular end caps.
    const double ex=double(lineSegment.second.x())-lineSegment.first.x();
    const double ey=double(lineSegment.second.y())-lineSegment.first.y();
    const double length=std::hypot(ex,ey);
    if(length==0)return MaxFloat;
    const double ux=ex/length,uy=ey/length;
    const double x=double(position.x())-lineSegment.first.x();
    const double y=double(position.y())-lineSegment.first.y();
    double first=0,last=MaxFloat;
    auto clip=[&](double coordinate,double speed,double low,double high){
        if(speed==0)return low<=coordinate && coordinate<=high;
        double t1=(low-coordinate)/speed,t2=(high-coordinate)/speed;
        if(t1>t2)std::swap(t1,t2);
        first=std::max(first,t1);
        last=std::min(last,t2);
        return first<=last;
    };
    if(!clip(x*ux+y*uy,velocity.x()*ux+velocity.y()*uy,0,length) ||
       !clip(-x*uy+y*ux,-velocity.x()*uy+velocity.y()*ux,-radius,radius))
        return MaxFloat;
    return float(first);
