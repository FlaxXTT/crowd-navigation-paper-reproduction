namespace obs {
std::vector<int> cut_seq(const std::vector<Vec>& p){return path_cuts(p);}
Str cut_catalog(){
    std::vector<Str> records;
    for(size_t j=0;j<m.cuts.size();++j){
        const auto& c=m.cuts[j];
        records.push_back("{\"id\":"+std::to_string(j+1)+",\"a\":"+vec(c.a)+",\"b\":"+vec(c.b)+",\"oa\":"+std::to_string(c.oa)+",\"ob\":"+std::to_string(c.ob)+"}");
    }
    return array(records,[](const Str& s){return s;});
}
}
