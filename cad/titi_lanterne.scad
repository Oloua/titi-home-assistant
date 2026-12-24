// =====================================================================
//  TITI "LANTERNE" - colonne cannelee, halo lumineux a 360 degres
//  Pi 5 + Active Cooler + NVMe Base, ReSpeaker Lite USB, HP 40 mm,
//  XIAO ESP32-S3, dongle Zigbee, bande LED WS2812B (144 LED/m, ~52 LED)
//  F6 = rendu, F7 = export STL
// =====================================================================
/* [Affichage] */
part = "assemblage"; // [assemblage, base, corps, halo, couvercle, brides, patins]
coupe = false;       // ouvre un quart pour voir l'interieur

/* [Forme] */
D       = 140;   // diametre
base_h  = 40;
body_h  = 62;
halo_h  = 14;    // hauteur totale de l'anneau translucide
lid_t   = 5;
nflute  = 60;    // nombre de cannelures

/* [Composants - A MESURER] */
spk_d  = 40;
spk_fl = 3;
spk_z  = 26;
mic_l  = 86;
mic_w  = 35;
mic_gap = 3;
dg_l = 75;     // longueur du dongle Zigbee, sans l antenne
dg_w = 26;
ant_d = 11;    // passage de l antenne du dongle (arriere)
ant_z = 9;     // hauteur de son axe dans le corps
xiao_l = 21;
xiao_w = 17.8;

/* [Vis] */
insert_d = 4.0;
pilot25  = 2.1;

/* [Hidden] */
$fn = 72;
eps = 0.01;
Ro = D/2;
ri_base = Ro - 3;
ri_body = Ro - 3.6;
engage = 1.2;                    // encastrement du halo
gap = halo_h - 2*engage;         // bande lumineuse visible
halo_ro = Ro - 2.6;
halo_ri = halo_ro - 1.8;
skirt_ro = 58;                   // support de la bande LED
rp = 52;                         // rayon des 3 colonnes de vis
angles = [90, 210, 330];

px0 = 48;  py0 = 46;             // Raspberry Pi
post_h = 5;  floor_t = 3;
nvme_z = floor_t + post_h;
pi_z   = nvme_z + 1.6 + 7;
pi_holes = [for (u=[3.5,61.5], v=[3.5,52.5]) [px0-u, py0-v]];
usb_x = px0 - 11.2;
usb_z = pi_z + 3.2;

module ring(ro, ri, h) {
  difference() { cylinder(r=ro, h=h); translate([0,0,-1]) cylinder(r=ri, h=h+2); }
}
module at_screws() { for (a=angles) rotate(a) translate([rp,0,0]) children(); }

// ------------------------------------------------------------------ base
module base() {
  difference() {
    union() {
      difference() {
        union() {
          cylinder(r1=Ro-2.5, r2=Ro, h=2.5);
          translate([0,0,2.5]) cylinder(r=Ro, h=base_h-2.5);
        }
        translate([0,0,floor_t]) cylinder(r=ri_base, h=base_h);
      }
      for (p=pi_holes) translate([p[0],p[1],floor_t-eps]) cylinder(d=6.5, h=post_h+eps);
      at_screws() cylinder(d=9, h=base_h);
      // manchon de la prise USB-C
      intersection() {
        translate([usb_x-8.5, py0+1.5, floor_t-eps]) cube([17, 30, usb_z+5.5-floor_t]);
        cylinder(r=Ro-1, h=base_h);
      }
    }
    for (p=pi_holes) translate([p[0],p[1],-1]) {
      cylinder(d=2.9, h=20); cylinder(d=5.4, h=3);
    }
    at_screws() translate([0,0,-1]) {
      cylinder(d=3.4, h=base_h+2); cylinder(d=6.5, h=base_h-4);
    }
    translate([usb_x-7, py0+1, usb_z-4.5]) cube([14, 40, 9]);       // USB-C
    for (x=[-24:6:36]) translate([x, -8, -1]) cube([3, 34, floor_t+2]); // air
    for (a=[120:6:240]) rotate(a) translate([Ro-6,-1.5,14]) cube([10,3,20]);
    for (a=[30:6:60])   rotate(a) translate([Ro-6,-1.5,14]) cube([10,3,20]);
    for (a=[45:90:315]) rotate(a) translate([54,0,-eps]) cylinder(d=11, h=0.8);
  }
}

// ----------------------------------------------------------------- corps
module fluted(h) {
  difference() {
    cylinder(r=Ro, h=h);
    for (i=[0:nflute-1]) rotate(i*360/nflute)
      translate([Ro+0.9,0,-1]) cylinder(r=2.5, h=h+2, $fn=32);
  }
}
module speaker_mount() {
  h = spk_z + 8;
  face = -61;                       // face avant du haut-parleur
  back = face + spk_fl + 0.4;
  intersection() {
    union() {
      for (s=[-1,1]) scale([s,1,1]) {
        translate([spk_d/2+0.3, -70, 0]) cube([2.7, 70+back+1.2, h]);
        translate([spk_d/2-3, back, 0]) cube([6, 1.2, h]);       // levre arriere
        translate([spk_d/2-3, -70, 0]) cube([6, 70+face, h]);    // appui avant
      }
      translate([-6, -70, 0]) cube([12, 70+back+1.2, spk_z-spk_d/2]); // butee
    }
    cylinder(r=ri_body+0.5, h=h);
  }
}
module cradle(w, l) {
  translate([0,0,2-eps]) linear_extrude(4) difference() {
    square([w+3.6, l+3.6], center=true);
    square([w+0.6, l+0.6], center=true);
    translate([0, -l/2]) square([10, 8], center=true);
  }
}
dg_pos = [24, 53 - dg_l/2];  xiao_pos = [-14, 22];
module corps() {
  difference() {
    union() {
      difference() { fluted(body_h); translate([0,0,-1]) cylinder(r=ri_body, h=body_h+2); }
      cylinder(r=ri_body+0.2, h=2);                 // cloison
      at_screws() cylinder(d=9, h=body_h);
      speaker_mount();
      translate([dg_pos[0], dg_pos[1], 0]) cradle(dg_w, dg_l);
      translate([xiao_pos[0], xiao_pos[1], 0]) cradle(xiao_w, xiao_l);
    }
    at_screws() {
      translate([0,0,-1]) cylinder(d=insert_d, h=8);
      translate([0,0,body_h-7]) cylinder(d=insert_d, h=8);
    }
    translate([0,0,body_h-engage]) ring(halo_ro+0.2, halo_ri-0.2, engage+1);
    translate([-55, -8, -1]) cube([15, 38, 4]);     // passage des cables
    for (dy=[-18,18], s=[-1,1])
      translate([dg_pos[0]+s*(dg_w/2+3.2)-1, dg_pos[1]+dy-2.25, -1]) cube([2,4.5,5]);
    for (s=[-1,1])
      translate([xiao_pos[0]+s*(xiao_w/2+3.2)-1, xiao_pos[1]-2.25, -1]) cube([2,4.5,5]);
    // sortie arriere de l'antenne Zigbee (trou oblong pour la tolerance)
    hull() for (z=[ant_z-1, ant_z+2])
      translate([dg_pos[0], 50, z]) rotate([-90,0,0]) cylinder(d=ant_d, h=30);
    // ouies verticales du haut-parleur, au creux des cannelures
    for (i=[-4:4]) rotate(270+i*360/nflute)
      translate([Ro-8, -1.2, 8+abs(i)*2.5]) cube([12, 2.4, 36-abs(i)*5]);
  }
}

// ------------------------------------------------------------------ halo
module halo() { ring(halo_ro, halo_ri, halo_h); }

// ------------------------------------------------------------- couvercle
// modelise face visible vers le bas = pret a imprimer
module mic_grille() {              // spirale de Fibonacci
  for (n=[1:230]) {
    r = 42*sqrt(n/230);  a = n*137.508;
    x = r*cos(a);  y = r*sin(a);
    if (!(abs(x)>31 && abs(y)>13))
      translate([x,y,-1]) cylinder(d=2.3, h=lid_t+2, $fn=20);
  }
}
module couvercle() {
  z = lid_t;
  difference() {
    union() {
      cylinder(r1=Ro-2, r2=Ro, h=2);
      translate([0,0,2]) cylinder(r=Ro, h=lid_t-2);
      translate([0,0,z-eps]) ring(skirt_ro, skirt_ro-2, gap+eps);
      scale([1,-1,1]) at_screws() translate([0,0,z-eps]) cylinder(d=9, h=gap+eps);
      for (sx=[-1,1], sy=[-1,1]) {
        translate([sx*38, sy*(mic_w/2+4.5), z-eps]) cylinder(d=7.5, h=mic_gap+1.6);
        translate([sx*38-4, sy>0 ? mic_w/2-2 : -mic_w/2-3, z-eps]) cube([8,5,mic_gap]);
      }
      for (sx=[-1,1]) translate([sx*(mic_l/2+1.3)-0.75, -8, z-eps]) cube([1.5,16,mic_gap+1.6]);
    }
    translate([0,0,z-engage]) ring(halo_ro+0.2, halo_ri-0.2, engage+1);
    mic_grille();
    scale([1,-1,1]) at_screws() translate([0,0,-1]) {
      cylinder(d=3.4, h=lid_t+gap+2); cylinder(d=6.4, h=10);
    }
    for (sx=[-1,1], sy=[-1,1])
      translate([sx*38, sy*(mic_w/2+4.5), 1.8]) cylinder(d=pilot25, h=20);
    translate([-4, -skirt_ro-1, z+gap-5]) cube([8, 5, 6]);   // fils de la bande
  }
}

module bride() {
  difference() {
    hull() for (s=[-1,1]) translate([0, s*(mic_w/2+4.5), 0]) cylinder(d=7, h=2.5);
    for (s=[-1,1]) translate([0, s*(mic_w/2+4.5), -1]) cylinder(d=2.9, h=5);
  }
}
module brides() { for (x=[-6,6]) translate([x,0,0]) bride(); }

// ----------------------------------------------- patins TPU (x4, sous la base)
module patins() { for (x=[0,14], y=[0,14]) translate([x,y,0]) cylinder(d=10.8, h=3); }

// ------------------------------------------------------------ assemblage
z_body = base_h;
z_top  = base_h + body_h;
z_lid  = z_top + gap;              // dessous du couvercle
module composants() {
  color("black")   translate([px0-85, py0-56, nvme_z]) cube([85,56,1.6]);
  color("green")   translate([px0-85, py0-56, pi_z]) cube([85,56,1.6]);
  color("silver")  translate([px0-58, py0-48, pi_z+1.6]) cube([44,40,13]);
  color("silver")  translate([px0-88, py0-55, pi_z+1.6]) cube([20,52,15.5]);
  color("dimgray") translate([0,-61, z_body+spk_z]) rotate([-90,0,0]) {
    cylinder(d=spk_d, h=spk_fl); cylinder(d=spk_d*0.65, h=20);
  }
  color("steelblue") translate([dg_pos[0]-dg_w/2, dg_pos[1]-dg_l/2, z_body+2]) cube([dg_w,dg_l,12]);
  color("purple")  translate([xiao_pos[0]-xiao_w/2, xiao_pos[1]-xiao_l/2, z_body+2]) cube([xiao_w,xiao_l,5]);
  color("white")   translate([0,0,z_top+1]) ring(skirt_ro+2.5, skirt_ro, 10);
  color("red")     translate([-mic_l/2,-mic_w/2, z_lid-mic_gap-1.6]) cube([mic_l,mic_w,1.6]);
}
module assemblage() {
  difference() {
    union() {
      color("#1f4e9c") render(convexity=10) base();
      color("#222222") for (a=[45:90:315]) rotate(a) translate([54,0,-2.2]) cylinder(d=10.8, h=3);
      color("#eeeeea") translate([0,0,z_body]) render(convexity=10) corps();
      color("#ffd58a") translate([0,0,z_top-engage]) render(convexity=10) halo();
      color("#1f4e9c") translate([0,0,z_lid+lid_t]) rotate([180,0,0]) render(convexity=10) couvercle();
    }
    if (coupe) rotate(-75) translate([0,0,-5]) cube([D, D, 200]);
  }
  if (coupe) {
    composants();
    color("gray") for (s=[-1,1]) translate([s*38,0,z_lid-mic_gap-4.1]) bride();
  }
}

if (part=="base")           base();
else if (part=="corps")     corps();
else if (part=="halo")      halo();
else if (part=="couvercle") couvercle();
else if (part=="brides")    brides();
else if (part=="patins")    patins();
else                        assemblage();
    