if(a.id==obs::selected){
    const auto& f=obs::f;
    obs::frames<<"{\"tick\":"<<tick<<",\"id\":"<<a.id<<",\"p0\":"<<obs::vec(f.p0)<<",\"v0\":"<<obs::vec(f.v0)
      <<",\"dir0\":"<<obs::vec(f.dir0)<<",\"p1\":"<<obs::vec(a.p)<<",\"v1\":"<<obs::vec(a.v)
      <<",\"speed0\":"<<obs::num(norm(f.v0))<<",\"speed1\":"<<obs::num(norm(a.v))<<",\"dist0\":"<<obs::num(f.d0)<<",\"dist1\":"<<obs::num(a.dist)
      <<",\"att\":"<<obs::vec(z.att)<<",\"pref\":"<<obs::vec(z.pref)<<",\"next\":"<<obs::vec(z.next)<<",\"force\":"<<obs::vec(z.force)
      <<",\"tau\":"<<obs::num(z.tau)<<",\"last0\":"<<obs::num(f.last0)<<",\"last1\":"<<obs::num(a.last_plan)
      <<",\"route0\":"<<f.key0<<",\"route5\":"<<f.key5<<",\"route10\":"<<obs::version(a.route)
      <<",\"ref5\":"<<obs::num(f.ref5)<<",\"att_station5\":"<<obs::num(f.station5)
      <<",\"accepted5\":"<<(f.accept5?"true":"false")<<",\"accepted10\":"<<(f.accept10?"true":"false")
      <<",\"cuts5\":"<<f.oldseq<<",\"cuts10\":"<<(f.accept10?f.newseq:f.oldseq)<<",\"conflicts\":"<<f.conflicts
      <<",\"stage10_status\":"<<obs::str(f.status)<<",\"graph10\":"<<obs::str(f.branch)<<",\"output10\":"<<obs::str(f.shape)
      <<",\"motion_cuts\":"<<obs::ints(obs::cut_seq({f.p0,a.p}))<<"}\n";
}
