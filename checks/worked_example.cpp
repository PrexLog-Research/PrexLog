// Worked example of the paper. A generated transfer log passes through the frozen encoder
// with its production settings. Every printed count comes from the frozen routines.
// Usage: worked_example log | json
#include "../code/bench/variants/binding.hpp"
#include <iostream>
#include <sstream>
using namespace logs;
using namespace logs::binding;
namespace {
// Interleaved transfers. An open row reports a 64-byte range, the ack row repeats its start.
// A stat row prints the fixed round trip of the transfer and a wait that loosely follows it.
std::string fixture(){
    u64 state=1;
    auto draw=[&](u64 n){state=state*6364136223846793005ull+1442695040888963407ull;return (state>>33)%n;};
    struct Transfer{u64 id,at,trip;bool open;};
    std::vector<Transfer> live;
    for(unsigned k=0;k<12;k++){auto id=100+draw(900),at=4096*(1+draw(4000));live.push_back({id,at,20+draw(70),false});}
    std::ostringstream out;
    for(unsigned row=0;row<240;row++){
        auto& t=live[draw(live.size())];
        if(draw(100)<16)out<<"stat req="<<t.id<<" rtt "<<t.trip<<" wait "<<t.trip+draw(40)<<" ms\n";
        else if(!t.open){
            out<<"open req="<<t.id<<" from="<<t.at<<" to="<<t.at+64<<"\n";t.open=true;
        }else{
            out<<"ack req="<<t.id<<" from="<<t.at<<" in "<<200+draw(700)<<" us\n";t.at+=64;t.open=false;
        }
    }
    return out.str();
}
std::string quoted(const std::string& s){
    std::string r="\"";for(unsigned char c:s){if(c=='"'||c=='\\')r+='\\';if(c>=32&&c<127)r+=char(c);}
    return r+"\"";
}
struct Plan{const char* name;PortPlan::Assignment plan;Int price;};
// The stages of Layout::write up to the proposal, called in the same order. Layout::write exchanges
// Tape::plain and Tape::delta when private coding wins a channel, so the two residuals are read here.
struct Proposal:Layout{
    using Layout::Layout;
    void fit(){
        baseline();scan<0>();if(config.contract)contracts.price(tree,ports,config);
        auto picked=ports.solve(tree,config);
        chosen.swap(picked.take);extra_port.swap(picked.extra);scan<1>();
    }
};
}
int main(int argc,char** argv){
    const std::string mode=argc==2?argv[1]:"";
    const std::string text=fixture();
    if(mode=="log"){std::cout<<text;return 0;}
    if(mode!="json"){std::cerr<<"worked_example log | json\n";return 2;}
    View raw(reinterpret_cast<const u8*>(text.data()),text.size());
    Config cfg;
    require(back(forward(raw,cfg),raw.size())==Buffer(raw.begin(),raw.end()),"exact recovery");
    Ledger d;d.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);d.fold_stable(cfg.dormant);d.allocate(cfg.roles,false);
    Layout run(d,cfg);run.compile();Buffer body;run.write(body);
    const auto& tree=run.tree;const auto& ports=run.ports;
    auto& o=std::cout;
    o<<"{\n \"input\":{\"rows\":"<<d.rows()<<",\"bytes\":"<<raw.size()<<",\"scalars\":";
    size_t scalars=0;for(unsigned p=0;p<d.num;p++)scalars+=d.col[p].size();
    o<<scalars<<"},\n \"settings\":{\"class_fee\":"<<cfg.fee<<",\"port_price\":"<<cfg.tariff<<",\"admission\":"<<cfg.admission<<",\"toll\":"<<cfg.toll<<",\"flag\":"<<cfg.flag<<",\"min_layout_rows\":"<<cfg.frequency<<"},\n \"sites\":[";
    std::vector<unsigned> count(d.dictionary.size());for(auto z:d.labels)count[z]++;
    bool comma=false;
    for(unsigned z=0;z<d.dictionary.size();z++)for(unsigned j=0;j<run.labels[z].size();j++){
        auto k=run.labels[z][j];
        o<<(comma?",":"")<<"\n  {\"site\":"<<k<<",\"layout\":"<<z<<",\"text\":"<<quoted(d.dictionary[z])<<",\"hole\":"<<j<<",\"rows\":"<<count[z]<<",\"channel\":"<<tree.site[k].a<<",\"reverse\":"<<tree.site[k].b
         <<",\"private\":"<<int(run.basis[k])<<",\"reads\":\""<<(run.chosen[k]?'K':'N')<<"\",\"second\":"<<int(run.extra_port[k])<<"}";comma=true;
    }
    o<<"],\n \"relations\":[";comma=false;
    std::map<u64,const Contracts::Pair*> ordered;for(auto& [key,e]:run.contracts.links)ordered[key]=&e;
    for(auto& [key,e]:ordered){
        Int w=0;for(auto& q:ports.edges)if(q.to==u32(key>>40)&&q.from==u32(key>>8)&&q.side==unsigned((key>>7)&1))w=q.saving;
        o<<(comma?",":"")<<"\n  {\"reader\":"<<(key>>40)<<",\"supplier\":"<<u32(key>>8)<<",\"interface\":\""<<(((key>>7)&1)?'K':'N')<<"\",\"contacts\":"<<e->observations<<",\"always\":["
         <<e->model[0].plain<<","<<e->model[1].plain<<","<<e->model[2].plain<<"],\"selective\":["<<e->model[0].selective-Int(e->observations)<<","<<e->model[1].selective-Int(e->observations)<<","<<e->model[2].selective-Int(e->observations)
         <<"],\"rule\":"<<int(e->kind)<<",\"reward\":"<<w<<"}";comma=true;
    }
    const auto n=tree.site.size();
    // Name, selection, and the price at which it was fitted. Rigid and ICM are read before exports are priced.
    std::vector<Plan> plans{{"rigid",{tree.best(cfg.fee),Code(n)},cfg.tariff},{"icm",ports.expand(tree,tree.choose(4,cfg.fee),cfg.tariff),cfg.tariff},
        {"optimum_at_price_0",ports.optimum(tree,cfg.fee,0),0},{"optimum_at_price_24",ports.optimum(tree,cfg.fee,cfg.tariff),cfg.tariff}};
    // Exhaustive reference for all readings and all second interfaces of this small system.
    require(n<=11,"small system");Int best=-(1ll<<60);size_t assignments=0;std::vector<std::string> optima;
    for(u32 mask=0;mask<(1u<<(2*n));mask++,assignments++){
        PortPlan::Assignment a{Code(n),Code(n)};
        for(u32 i=0;i<n;i++){a.take[i]=(mask>>i)&1;a.extra[i]=(mask>>(n+i))&1;}
        auto got=ports.value(tree,a,cfg.fee,cfg.tariff);
        if(got<best)continue;
        if(got>best){best=got;optima.clear();}
        std::string text;for(auto v:a.take)text+=v?'K':'N';
        text+=' ';for(auto v:a.extra)text+=v?'1':'0';
        optima.push_back(text);
    }
    require(best==ports.value(tree,plans.back().plan,cfg.fee,cfg.tariff),"cut equals enumeration");
    o<<"],\n \"enumerated\":"<<assignments<<",\n \"optima_at_price_24\":[";comma=false;
    for(auto& text:optima){o<<(comma?",":"")<<quoted(text);comma=true;}
    o<<"],\n \"plans\":{";comma=false;
    for(auto& q:plans){
        Int k=std::count(q.plan.extra.begin(),q.plan.extra.end(),1),u=ports.value(tree,q.plan,cfg.fee,0);
        o<<(comma?",":"")<<"\n  \""<<q.name<<"\":{\"fitted_price\":"<<q.price<<",\"reward_U\":"<<u<<",\"second_exports\":"<<k<<",\"score_at_price_24\":"<<u-Int(cfg.tariff)*k<<",\"reads\":\"";
        for(auto v:q.plan.take)o<<(v?'K':'N');
        o<<"\",\"exports_both\":\"";for(auto v:q.plan.extra)o<<int(v);
        o<<"\"}";comma=true;
    }
    o<<"},\n \"decoder\":{";comma=false;
    std::string formats;
    for(const char* name:{"rigid","onesided","icm","bind"}){
        auto c=*recognize(name);Buffer coded=forward(raw,c);
        Ledger e;e.take(raw,true,c.bundle,c.lex,c.hex,c.calendar);e.fold_stable(c.dormant);e.allocate(c.roles,false);
        Layout w(e,c);w.compile();Buffer b;w.write(b);
        size_t rules=0,none=0,routed=0,used=0;
        Reader rd{b};Ledger f=e;for(unsigned p=0;p<f.num;p++){f.col[p].values.clear();f.col[p].widths.clear();}
        Layout r(f,c);r.compile();r.read(rd);rd.end();
        for(unsigned p=0;p<f.num;p++){
            require(f.col[p].values==e.col[p].values,"decoded channel");routed+=r.tape[p].mode>=2;
            for(auto& [key,z]:r.tape[p].stored)(z.option>=1&&z.option<=6?rules:none)++;
            if(r.tape[p].mode>=2)for(auto v:w.tape[p].from)used+=v!=0;
        }
        if(c.method==0){
            formats="";
            for(unsigned p=0;p<f.num;p++){
                formats+=(p?",":"")+std::string("\n  {\"channel\":")+std::to_string(p)+",\"mode\":"+std::to_string(r.tape[p].mode)+",\"rule_stream\":[";
                for(size_t q=0;q<r.tape[p].rules.size();q++)formats+=(q?",":"")+std::to_string(r.tape[p].rules[q]);
                formats+="],\"entries\":"+std::to_string(r.tape[p].stored.size())+"}";
            }
        }
        o<<(comma?",":"")<<"\n  \""<<name<<"\":{\"program_bytes\":"<<b.size()<<",\"routed_channels\":"<<routed<<",\"substitutions\":"<<used<<",\"rules\":"<<rules<<",\"entries_without_rule\":"<<none<<"}";comma=true;
    }
    // Every numeric occurrence before and after the channel decision. Residuals come from the proposal
    // stage. The emitted number is the one that the decoder reads: the value itself in an ordinary
    // channel, the private residual in a private channel, the proposed residual in a routed channel.
    Ledger e;e.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);e.fold_stable(cfg.dormant);e.allocate(cfg.roles,false);
    Proposal stage(e,cfg);stage.compile();stage.fit();
    require(stage.chosen==run.chosen&&stage.extra_port==run.extra_port&&stage.basis==run.basis,"same selection");
    Ledger f=e;for(unsigned p=0;p<f.num;p++){f.col[p].values.clear();f.col[p].widths.clear();}
    Layout wire(f,cfg);wire.compile();Reader source{body};wire.read(source);source.end();
    std::vector<std::vector<Int>> emitted(e.num);size_t proposed=0,routed=0;
    {
        // Decode the streams a second time without inverting the predictions.
        Reader rd{body};rd.take(n);rd.take(n);
        for(unsigned p=0;p<e.num;p++){
            Column c;c.row=e.col[p].row;take_width(rd,c);auto kind=rd.get();require(kind==wire.tape[p].mode,"channel mode");
            if(kind==2)rd.take(c.size());
            if(kind==3)rd.take(rd.count(2*c.size()));
            read_wire(rd,c);
            for(size_t i=0;i<c.size();i++){
                auto& t=stage.tape[p];
                Int want=kind==0?Int(e.col[p].values[i]):unfold(kind==1?t.plain[i]:t.delta[i]);
                Int got=kind==0?Int(c.values[i]):unfold(c.values[i]);
                require(got==want,"emitted number");emitted[p].push_back(got);
                proposed+=t.from[i]!=0;routed+=kind>=2&&t.from[i]!=0;
            }
        }
        rd.end();
    }
    o<<"},\n \"channels\":["<<formats<<"],\n \"proposed_references\":"<<proposed<<",\"stored_references\":"<<routed
     <<",\n \"trace_fields\":[\"row\",\"hole\",\"channel\",\"site\",\"value\",\"predictor\",\"private\",\"proposed\",\"emitted\"],\n \"trace\":[";comma=false;
    std::array<u32,space> at{};
    for(u32 t=0;t<e.rows();t++){auto z=e.labels[t];for(unsigned j=0;j<e.route[z].size();j++){
        auto p=e.route[z][j];auto i=at[p]++;auto& q=stage.tape[p];
        o<<(comma?",":"")<<"\n  ["<<t<<","<<j<<","<<int(p)<<","<<run.labels[z][j]<<","<<e.col[p].values[i]<<","<<int(q.from[i])<<","<<unfold(q.plain[i])<<","<<unfold(q.delta[i])<<","<<emitted[p][i]<<"]";comma=true;
    }}
    o<<"]\n}\n";
}
