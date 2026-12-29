#include "../variants/binding.hpp"
#include <random>
#include <iostream>
using namespace logs;
using namespace logs::binding;
int main(){
    std::mt19937_64 g(271617);size_t count=0;
    for(unsigned rep=0;rep<333;rep++){
        Program z;unsigned n=1+g()%12;
        for(unsigned i=0;i<n;i++)z.site.push_back({u32(g()%5),u32(g()%4)});
        z.resize();
        for(unsigned i=0;i<n*n;i++){
            unsigned a=g()%n,b=g()%n;
            z.credit(a,b,g()%2,Int(g()%1024)-11);
        }
        auto price=Int(g()%4096);
        auto y=z.best(price);
        auto optimum=z.utility(y,price);
        for(unsigned mask=0;mask<(1u<<n);mask++){
            Code test(n);
            for(u32 i=0;i<n;i++)test[i]=(mask>>i)&1;
            require(z.utility(test,price)<=optimum,"incorrect cut optimum");count++;
        }
        for(unsigned k=1;k<=4;k++)require(z.utility(z.choose(k,price),price)<=optimum,"incorrect control bound");
    }
    for(u32 i=0;i<180000;i++){
        Int v=i%4==0?Int(maxval)-1:i%4==1?0:Int(g()%maxval),anchor=g()%maxval;
        auto w=displace(v,anchor);require(w<maxval&&place(w,anchor)==v,"modular inverse");
    }
    std::cout<<"PASS 333 graph optima against "<<count<<" assignments, 180000 circular inversions\n";
}
