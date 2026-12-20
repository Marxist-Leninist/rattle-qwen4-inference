int main(int argc,char **argv,char **env){
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 _setmode(1,_O_BINARY);_setmode(2,_O_BINARY);
 QueryPerformanceFrequency(&freq);
 base=(U)rt_origin;
 U *settings=(U*)(base+0x9da90),*bounds=(U*)(base+0x1009db20);
 settings[0]=(U)settings+128;settings[1]=0x10000000;settings[2]=0x700000;
 size_t size=0;int ec=0;
 for(int i=0;i<argc;i++)size+=strlen(argv[i])+1;
 for(int i=0;env[i];i++)if(!strncmp(env[i],"Q4_",3)){size+=strlen(env[i])+1;ec++;}
 char **v=calloc(argc+ec+2,sizeof *v),*p=calloc(1,size+32);
 if(!v||!p)return 2;
 bounds[0]=(U)p;bounds[3]=(U)v;
 for(int i=0;i<argc;i++){v[i]=p;strcpy(p,argv[i]);p+=strlen(p)+1;}
 bounds[1]=(U)p;bounds[4]=(U)&v[argc+1];
 int j=argc+1;
 for(int i=0;env[i];i++)if(!strncmp(env[i],"Q4_",3)){
    v[j++]=p;strcpy(p,env[i]);p+=strlen(p)+1;
 }
 bounds[2]=(U)p;bounds[5]=(U)&v[j+1];
 const char *nt=getenv("Q4_THREADS");
 start_workers(nt?(unsigned)atoi(nt):1);
 return (int)rt_enter(guard(),0,0,0);
}
