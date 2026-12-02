if(obs::capture){
    std::vector<obs::Str> ordered;
    for(size_t j=1;j<c.cells.size();++j){
        const auto& cell=m.cells[c.cells[j-1]];
        auto it=std::find(cell.neighbors.begin(),cell.neighbors.end(),c.cells[j]);
        if(it==cell.neighbors.end())throw std::runtime_error("missing corridor door");
        const auto& door=cell.doors.at(it-cell.neighbors.begin());
        ordered.push_back("{\"left\":"+obs::vec(door.left)+",\"right\":"+obs::vec(door.right)+"}");
    }
    obs::geometry_data="{\"start\":"+obs::vec(a.p)+",\"goal\":"+obs::vec(b.p)+",\"cell_ids\":"+obs::ints(c.cells)+",\"cells\":"+
        obs::array(c.cells,[](int cell){return obs::points(m.cells[cell].poly);})+",\"doors\":"+
        obs::array(ordered,[](const auto& s){return s;})+",\"cuts\":"+obs::ints(c.cuts)+",\"spine\":"+obs::points(c.spine)+",\"funnel\":"+obs::points(line)+"}";
}
