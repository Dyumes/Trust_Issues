//TODO: NOT WORKING PROPERLY FOR NOW
var doc = window.parent.document;
var GRAPH = '[data-testid="stVegaLiteChart"]'; //ALTAIR GRAPH

//PANEL OF THE TAB SHOWN, OR LABELED BY THE TAB ID
function shownPanel(tab) {
    if (tab) {
        var id = tab.getAttribute("aria-controls");
        if (id && doc.getElementById(id)) {
            return doc.getElementById(id); 
        }
        var byLabel = doc.querySelector('[aria-labelledby="' + tab.id + '"]');
        if (byLabel) { 
            return byLabel; 
        }
    }
    //IF NOT, FIRST PANEL VISIBLE
    var panels = doc.querySelectorAll('.st-key-stats_body [role="tabpanel"]');
    for (var i = 0; i < panels.length; i++) {
        if (panels[i].offsetParent !== null) {
            return panels[i]; 
        }
    }
    return null;
}

//SCROLL DOWN SO THE GRAPHS OF THE TAB SHOWN ARE FULLY VISIBLE, WHEN WE ARRIVED AND TAB IS CLICKED
function scrollToGraphs(tab) {
    var tries = 0;
    var timer = setInterval(function() {
        var panel = shownPanel(tab);
        var graphs = panel ? panel.querySelectorAll(GRAPH) : [];
        var last = graphs.length ? graphs[graphs.length - 1] : null;
        var drawn = last ? last.querySelector("canvas, svg") : null;
        tries += 1;
        if (drawn || tries > 50) { //CHECK JUST IF THE LAST GRAPH IS DRAWN, OR GIVEUP AFTER 5s
            clearInterval(timer);
            setTimeout(function() { //JUST TO LET THE GRAPH TAKE ITS FINAL SIZE
                var target = panel || last;
                if (target) {
                    target.style.scrollMarginBottom = "32px"; //SOME SPACE UNDER IT
                    target.scrollIntoView({behavior: "smooth", block: "end"});
                }
            }, 250);
        }
    }, 100);
}

//ARRIVING ON THE PAGE-> THE TAB SELECTED BY DEFAULT
scrollToGraphs(doc.querySelector('.st-key-stats_body [role="tab"][aria-selected="true"]'));

//CLICK ON A TAB (ONE LISTENER PER TAB, NOT ADDED TWICE)
doc.querySelectorAll('.st-key-stats_body [role="tab"]').forEach(function(tab) {
    if (!tab.dataset.tiScroll) {
        tab.dataset.tiScroll = "1";
        tab.addEventListener("click", function() { scrollToGraphs(tab); });
    }
});