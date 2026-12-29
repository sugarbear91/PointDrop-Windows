#define wmain engine_entry
#include "../native/engine.c"
#undef wmain
#include <assert.h>

int main(void) {
    nframes=1;
    assert(select_frame(-1,0,1,0)==-1);
    assert(select_frame(-1,1,1,0)==0);
    assert(select_frame(0,1,300,100)==0);
    assert(select_frame(0,0,320,100)==-1);
    nframes=3;
    assert(select_frame(0,1,99,100)==0);
    assert(select_frame(0,1,100,100)==1);
    assert(select_frame(1,1,200,200)==2);
    assert(select_frame(2,1,300,300)==0);
    assert(select_frame(2,0,290,300)==-1);
    assert(select_frame(-1,1,291,300)==0);
    puts("PASS: pressed, held, release, delay, loop and restart");
    return 0;
}
