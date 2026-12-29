// Reconstruct physical streams from the locked archive. Check every chosen
// closure using exact public reader semantics plus an independent accounting pass.
#define VARIANT "variants/binding.hpp"
#define main stored_program
#include "chunkio.cpp"
#undef main
namespace tally {
using namespace logs::binding;
struct Point{Int utility=0;u64 dual=0,total=0;};
struct Totals{
    u64 sites=0,native=0,aggregate=0,distinct=0,profitable=0,pairs=0,channels=0,choose=0,ordinary=0,local=0,bitmap=0,script=0;
    u64 scalar=0,plain=0,first=0,recent=0,worked=0,active=0,dual_contacts=0;
    Point free,cheap,fit,sparse,rigid,approx;
    void dump(const std::string& k,unsigned j,size_t n)const{
        std::cout<<k<<','<<j<<','<<n;
        for(auto x:{sites,native,aggregate,distinct,profitable,pairs,channels,choose,ordinary,local,bitmap,script,scalar,plain,first,recent,worked,active,dual_contacts})std::cout<<','<<x;
        for(auto& point:{free,cheap,fit,sparse,rigid,approx})std::cout<<','<<point.utility<<','<<point.dual<<','<<point.total;
        std::cout<<"\n";
    }
};
Point score(const Program& p,const PortPlan& port,const PortPlan::Assignment& a,Int cost){
    std::vector<u8> present(2*groups);Point val;
    for(unsigned j=0;j<a.take.size();j++){
        auto which=a.take[j];
        auto label=which?p.site[j].b+groups:p.site[j].a;
        if(!present[label])val.utility-=cost;
        present[label]=1;val.dual+=a.extra[j];
    }
    for(const auto& e:port.edges){
        if(a.take[e.to]!=e.side)continue;
        if(a.take[e.from]!=e.side&&!a.extra[e.from])continue;
        val.utility+=e.saving;val.total++;
    }
    require(val.utility==port.value(p,a,cost,0),"unpriced utility");
    return val;
}
void accounts(const Layout& layout,const Layout& original,Totals& t){
    auto& tree=layout.tree;auto& port=layout.ports;auto cfg=layout.config;
    Int n=tree.site.size(),scale=n+1;
    t.sites=n;t.native=std::count(layout.chosen.begin(),layout.chosen.end(),1);
    t.aggregate=layout.contracts.links.size();t.distinct=tree.pairs.size();t.profitable=port.edges.size();
    for(auto e:port.edges)t.pairs+=e.from!=e.to;
    auto fit=PortPlan::Assignment{layout.chosen,layout.extra_port};
    auto compute=[&](const PortPlan::Assignment& sol){return score(tree,port,sol,cfg.fee);};
    t.fit=compute(fit);
    if(n){
        auto lex=port;
        for(auto& e:lex.edges){
            require(e.saving<((Int(1)<<59)/scale),"scaled objective overflow");
            e.saving*=scale;
        }
        auto solution=lex.optimum(tree,Int(cfg.fee)*scale,1);
        t.free=compute(solution);
        auto relaxed=port.optimum(tree,cfg.fee,0);
        require(t.free.utility==compute(relaxed).utility,"free lexicographic");
        t.cheap=compute(port.optimum(tree,cfg.fee,4));
        t.sparse=compute(port.optimum(tree,cfg.fee,128));
        t.rigid=compute({tree.best(cfg.fee),Code(n)});
        t.approx=compute(port.expand(tree,tree.choose(4,cfg.fee),cfg.tariff));
        require(t.free.dual>=t.cheap.dual&&t.cheap.dual>=t.fit.dual&&t.fit.dual>=t.sparse.dual&&t.rigid.dual==0,"monotonicity");
        require(t.free.utility>=t.cheap.utility&&t.cheap.utility>=t.fit.utility&&t.fit.utility>=t.sparse.utility&&t.sparse.utility>=t.rigid.utility,"unpriced monotonicity");
        for(auto q:{t.free,t.cheap,t.sparse,t.rigid,t.approx}){
            require(t.fit.utility-Int(t.fit.dual)*cfg.tariff>=q.utility-Int(q.dual)*cfg.tariff,"fitted optimality");
        }
    }
    for(unsigned j=0;j<layout.d.num;j++){
        auto& m=original.tape[j];auto& u=layout.tape[j];
        t.channels++;t.choose+=m.mode>=2;
        auto z=layout.d.col[j].size();t.scalar+=z;
        if(m.mode==0)t.ordinary+=z;
        else if(m.mode==1)t.local+=z;
        else if(m.mode==2){t.bitmap+=z;require(u.from==m.from,"dense programs");}
        else {t.script+=z;require(m.rules==u.rules,"contract stream");}
    }
    // Play the decoder-visible neighbor and lookup references without using
    // the solver's export map. Count actual use after column routing.
    std::vector<Layout::Memo> history(32768);
    std::vector<u8> cross(n);std::array<unsigned,space> at{};
    auto& d=layout.d;
    for(auto z:d.labels){
        Layout::Mark last;auto& sites=layout.labels[z];auto& cols=d.route[z];
        for(unsigned j=0;j<cols.size();j++){
            auto here=sites[j],lane=unsigned(cols[j]);u32 i=at[lane]++;
            auto x=Int(d.col[lane].values[i]);auto side=layout.chosen[here];
            u64 id=u64(last.value)^u64(lane)*13101047283211ull;
            auto& slot=history[(id*0x9e3779b97f4a7c15ull)>>49];
            auto rule=layout.tape[lane].from[i];
            if(rule){
                t.worked++;
                if(original.tape[lane].mode>=2){
                    auto src=side?slot.mark:last;
                    require(src.k!=missing&&(!side||(j&&slot.id==id)),"available donor");
                    if(layout.chosen[src.k]!=side){
                        require(layout.extra_port[src.k],"authorized opposite interface");
                        ++t.dual_contacts;cross[src.k]=1;
                    }
                    if(rule==1)++t.plain;
                    else if(rule==2)++t.first;
                    else if(rule==3)++t.recent;
                    else require(false,"unrecognized expression");
                }
            }
            if(j)slot={id,{here,x}};
            last={here,x};
        }
    }
    t.active=std::count(cross.begin(),cross.end(),1);
    require(t.active<=t.fit.dual&&t.plain+t.first+t.recent<=t.worked&&t.worked<=t.scalar,"activation accounting");
}
Totals inspect(View frame,View raw){
    Reader f{frame};auto len=f.count(limit);auto data=xunpack(f.take(f.left()),len);
    Reader rd{data};auto rle=rd.get();require(rle<=1,"run marker");auto n=raw.size();View lens;
    if(rle){n=rd.count(n);lens=rd.take(rd.count(n));}
    Ledger d;d.read(rd,n);
    Config cfg;
    require(rd.get()==cfg.roles&&rd.get()==cfg.pairing&&rd.get()==cfg.physics&&rd.get()==cfg.primary,"profile");
    require(rd.num()==cfg.frequency&&rd.num()==cfg.quota,"clause count");
    d.allocate(cfg.roles,true);Civil wall;wall.read(rd,n,d.rows());
    for(auto& c:wall.channel)if(c.size()){take_width(rd,c);read_wire(rd,c);}
    auto source=rd.b.subspan(rd.pos);
    Layout original(d,cfg);original.compile();original.read(rd);rd.end();
    auto bytes=d.bytes(wall.rest);if(wall.marker)bytes=wall.restore(bytes,n);
    if(rle)bytes=duplicate(bytes,lens,raw.size());
    require(std::equal(bytes.begin(),bytes.end(),raw.begin(),raw.end()),"restored frame");
    Layout layout(d,cfg);layout.compile();Buffer copy;layout.write(copy);
    require(std::equal(copy.begin(),copy.end(),source.begin(),source.end()),"regenerated binding body");
    require(layout.chosen==original.chosen&&layout.extra_port==original.extra_port&&layout.basis==original.basis,"choices");
    Totals t;if(d.num)accounts(layout,original,t);
    return t;
}
void census(fs::path files,fs::path input,unsigned workers){
    Mapped src(input);
    auto stream=src.bytes();
    Mapped top(files/slot(0,true));
    unsigned n=unpack_meta(top.bytes()).parts;
    std::vector<size_t> offsets{0};
    for(unsigned j=0;j<n;j++){
        Mapped data(files/slot(j,true));auto info=unpack_meta(data.bytes());
        require(info.index==j&&info.parts==n&&info.method==type_x,"frame profile");
        offsets.push_back(offsets.back()+info.size);
    }
    require(stream.size()==offsets.back(),"file");
    std::vector<Totals> result(n);
    execute(workers,n,[&](size_t j){
        Mapped data(files/slot(j,true));
        Reader rd{data.bytes().subspan(header)};

        auto reference=stream.subspan(offsets[j],offsets[j+1]-offsets[j]);
        result[j]=inspect(rd.b,reference);

        drop_pages(reference);
    });
    for(size_t i=0;i<n;i++)result[i].dump(input.stem().string(),i,offsets[i+1]-offsets[i]);
}
}
int main(int argc,char**argv){
    try{
        require(argc==5,"archive-tree source project workers");
        std::string key=argv[3];
        tally::census(fs::path(argv[1])/key/"frames",fs::path(argv[2])/key/(key+".log"),positive(argv[4],8));
        return 0;
    }catch(const std::exception& e){std::cerr<<"account "<<e.what()<<"\n";return 1;}
}
