// =========================================================================
// PROJET "TITI" v2 - Boîtier Home Assistant Vocal 100% Local
// AVEC FIXATIONS INTERNES COMPLÈTES (Pi 5, HP, OLED, Anneau LED, Cloison, Base, Couvercle)
// Matériel : Raspberry Pi 5 + Pimoroni NVMe Base + Active Cooler +
//            ReSpeaker 2-Mics HAT + HP 40-50mm + OLED + Anneau LED WS2812B
// =========================================================================

// --- CHOIX DE LA PIÈCE À EXPORTER (F6 puis Fichier -> Exporter -> STL) ---
// "all"       = aperçu éclaté / assemblé des 4 pièces (ne pas imprimer tel quel)
// "base"      = socle effet bois noyer (entretoises Pi 5 + bossages M3 liaison corps)
// "body"      = corps principal anthracite (grille HP + supports HP + berceau OLED + cloison + bossages)
// "lid"       = couvercle supérieur (gorge LED + plots maintien LED + fixation micros/bouton)
// "diffuser"  = anneau diffuseur PLA blanc translucide
part = "all"; // ["all", "base", "body", "lid", "diffuser"]

// --- PARAMÈTRES GLOBAUX ---
$fn = 64;
box_w = 110;          // Largeur extérieure (mm)
box_d = 110;          // Profondeur extérieure (mm)
corner_r = 16;        // Rayon des coins arrondis (mm)
wall = 3.0;           // Épaisseur des parois (mm)
tolerance = 0.35;     // Jeu d'emboîtement (mm)

// Hauteurs des 3 étages
base_h = 26;          // Hauteur de la base bois (mm)
body_h = 122;         // Hauteur du corps principal (mm)
lid_h = 18;           // Hauteur du couvercle supérieur (mm)

// --- COMPOSANTS EN FAÇADE (Fixations internes incluses) ---
// Haut-parleur 3W 4 Ohms (Ø 40mm ou 50mm)
speaker_d = 46;             // Diamètre de la zone de grille (mm)
speaker_z = 44;             // Hauteur du centre du HP dans le corps (mm)
speaker_mount_hole = 36;    // Entraxe des 4 vis de fixation du HP (carré 36x36mm pour HP 40-50mm)

// Écran OLED 0.96" ou 1.3" (SSD1306 / SH1106)
oled_w = 27.5;              // Largeur fenêtre visible (mm)
oled_h = 14.5;              // Hauteur fenêtre visible (mm)
oled_z = 92;                // Hauteur du centre OLED dans le corps (mm)
oled_mount_w = 23.0;        // Entraxe horizontal des trous de fixation du PCB OLED (mm)
oled_mount_h = 23.0;        // Entraxe vertical des trous de fixation du PCB OLED (mm)

// --- COMPOSANTS SUR LE DESSUS (Couvercle) ---
// Anneau LED WS2812B (16 ou 24 LEDs)
led_outer_d = 76;           // Diamètre extérieur (mm)
led_inner_d = 58;           // Diamètre intérieur (mm)
diffuser_h = 2.0;           // Épaisseur du diffuseur blanc translucide (mm)

// Bouton central Mute / Réveil
button_d = 16;              // Diamètre du trou central (mm)

// --- DÉCOUPES ARRIÈRE (dans la base bois) ---
usbc_w = 14;
usbc_h = 8;
usb_zigbee_w = 16;
usb_zigbee_h = 10;

// --- VISSERIE / INSERTS M3 & M2.5 ---
screw_offset = 10;          // Distance des 4 bossages de coins (mm)
insert_m3_d = 4.2;          // Alésage insert laiton M3 (ou 2.8 pour vis directe)
insert_m25_d = 3.6;         // Alésage insert laiton M2.5 (ou 2.2 pour vis directe)
insert_m2_d = 2.0;          // Alésage vis M2 auto-taraudeuse (OLED / petits modules)

// =========================================================================
// MODULES UTILITAIRES
// =========================================================================

module rounded_prism(w, d, h, r) {
    hull() {
        for (x = [-w/2 + r, w/2 - r])
            for (y = [-d/2 + r, d/2 - r])
                translate([x, y, 0]) cylinder(r=r, h=h);
    }
}

module corner_positions() {
    for (x = [-box_w/2 + screw_offset, box_w/2 - screw_offset])
        for (y = [-box_d/2 + screw_offset, box_d/2 - screw_offset])
            translate([x, y, 0]) children();
}

// Bossage cylindrique avec alésage interne
module boss(outer_d, inner_d, h) {
    difference() {
        cylinder(d=outer_d, h=h);
        translate([0, 0, -0.1]) cylinder(d=inner_d, h=h + 0.2);
    }
}

// =========================================================================
// PIÈCE 1 : BASE EFFET BOIS NOYER
// Fixations : 4 entretoises Pi 5 + NVMe (M2.5) + 4 trous M3 par dessous vers le corps
// =========================================================================
module titi_base() {
    color([0.45, 0.27, 0.14])
    difference() {
        union() {
            // Coque extérieure avec chanfrein bas
            hull() {
                translate([0, 0, 0]) rounded_prism(box_w - 4, box_d - 4, 2, corner_r - 2);
                translate([0, 0, 3]) rounded_prism(box_w, box_d, base_h - 3, corner_r);
            }
            // Lèvre d'emboîtement qui rentre dans le corps principal
            translate([0, 0, base_h])
                rounded_prism(box_w - 2*wall - 2*tolerance, box_d - 2*wall - 2*tolerance, 5, corner_r - wall);
        }

        // Évidement intérieur (fond 3mm)
        translate([0, 0, wall])
            rounded_prism(box_w - 2*wall, box_d - 2*wall, base_h + 10, corner_r - wall);

        // 4 empreintes sous la base pour patins antidérapants (Ø 12mm)
        for (x = [-box_w/2 + 22, box_w/2 - 22])
            for (y = [-box_d/2 + 22, box_d/2 - 22])
                translate([x, y, -0.1]) cylinder(d=12.4, h=1.0);

        // 4 passages de vis M3 traversants sous la base (pour visser la base au corps)
        corner_positions() {
            translate([0, 0, -0.1]) cylinder(d=3.4, h=wall + 10);
            // Lamage pour noyer la tête de vis M3
            translate([0, 0, -0.1]) cylinder(d=6.2, h=2.0);
        }

        // Grille d'entrée d'air sous le socle (Active Cooler Pi 5)
        for (i = [-24:8:24])
            translate([i, 0, -1]) cube([3.5, 44, 6], center=true);

        // Découpe arrière USB-C (alim 27W Pi 5)
        translate([-18, box_d/2, 12])
            rotate([90, 0, 0])
            hull() {
                translate([-usbc_w/2 + usbc_h/2, 0, -2]) cylinder(d=usbc_h, h=wall+8);
                translate([ usbc_w/2 - usbc_h/2, 0, -2]) cylinder(d=usbc_h, h=wall+8);
            }

        // Découpe arrière USB / Clé Zigbee
        translate([18, box_d/2, 13])
            rotate([90, 0, 0])
            hull() {
                translate([-usb_zigbee_w/2 + 2, -usb_zigbee_h/2 + 2, -2]) cylinder(r=2, h=wall+8);
                translate([ usb_zigbee_w/2 - 2, -usb_zigbee_h/2 + 2, -2]) cylinder(r=2, h=wall+8);
                translate([-usb_zigbee_w/2 + 2,  usb_zigbee_h/2 - 2, -2]) cylinder(r=2, h=wall+8);
                translate([ usb_zigbee_w/2 - 2,  usb_zigbee_h/2 - 2, -2]) cylinder(r=2, h=wall+8);
            }
    }

    // 4 Colonnettes internes aux coins (guident les vis M3 vers les inserts du corps)
    color([0.45, 0.27, 0.14])
    translate([0, 0, wall])
    corner_positions()
        boss(8.5, 3.4, base_h - wall);

    // 4 Entretoises internes pour fixer le Raspberry Pi 5 + NVMe Base (entraxe 58 x 49 mm)
    color([0.45, 0.27, 0.14])
    translate([0, 4, wall])
    for (x = [-29, 29])
        for (y = [-24.5, 24.5])
            translate([x, y, 0])
                boss(7.0, insert_m25_d, 7.0);
}

// =========================================================================
// PIÈCE 2 : CORPS PRINCIPAL ANTHRACITE
// Fixations : 4 inserts M3 bas (base) + 4 inserts M3 haut (couvercle) +
//             4 plots de fixation HP + 4 plots de fixation OLED + cloison
// =========================================================================
module titi_body() {
    color([0.20, 0.22, 0.24])
    difference() {
        union() {
            rounded_prism(box_w, box_d, body_h, corner_r);
        }

        // Évidement intérieur
        translate([0, 0, -1])
            rounded_prism(box_w - 2*wall, box_d - 2*wall, body_h + 2, corner_r - wall);

        // Fenêtre écran OLED en façade (-Y)
        translate([0, -box_d/2 + wall/2, oled_z])
            hull() {
                for (dx = [-oled_w/2 + 2, oled_w/2 - 2])
                    for (dz = [-oled_h/2 + 2, oled_h/2 - 2])
                        translate([dx, 0, dz]) rotate([90, 0, 0]) cylinder(r=2, h=wall+6, center=true);
            }

        // Grille géométrique nid d'abeille haut-parleur en façade (-Y)
        translate([0, -box_d/2 + wall/2, speaker_z])
        for (gx = [-24:8:24])
            for (gz = [-24:8:24])
                if (sqrt(gx*gx + gz*gz) <= speaker_d/2 + 3)
                    translate([gx, 0, gz])
                        rotate([90, 0, 0])
                        cylinder(d=4.8, h=wall+6, center=true, $fn=6);

        // Grille d'extraction d'air chaud à l'arrière (+Y)
        translate([0, box_d/2 - wall/2, 35])
        for (z = [0:7:35])
            translate([0, 0, z])
                cube([48, wall+6, 3.2], center=true);
    }

    // Cloison interne horizontale (sépare le Pi 5 chaud du compartiment audio/micros)
    color([0.20, 0.22, 0.24])
    difference() {
        translate([0, 0, 20])
            rounded_prism(box_w - 2*wall, box_d - 2*wall, 2.5, corner_r - wall);
        // Passe-câbles arrière pour nappes GPIO / Audio / Écran / LED
        translate([0, 18, 19]) cube([42, 16, 5], center=true);
    }

    // --- 4 BOSSAGES INFÉRIEURS (Inserts M3 pour visser la Base) ---
    color([0.20, 0.22, 0.24])
    translate([0, 0, 0])
    corner_positions()
        boss(9.0, insert_m3_d, 14);

    // --- 4 BOSSAGES SUPÉRIEURS (Inserts M3 pour visser le Couvercle) ---
    color([0.20, 0.22, 0.24])
    translate([0, 0, body_h - 14])
    corner_positions()
        boss(9.0, insert_m3_d, 14);

    // --- FIXATIONS INTERNES HAUT-PARLEUR (4 plots M3 face interne avant) ---
    color([0.20, 0.22, 0.24])
    translate([0, -box_d/2 + wall, speaker_z])
    for (sx = [-speaker_mount_hole/2, speaker_mount_hole/2])
        for (sz = [-speaker_mount_hole/2, speaker_mount_hole/2])
            translate([sx, 0, sz])
                rotate([-90, 0, 0])
                boss(7.5, insert_m3_d, 7.0);

    // --- FIXATIONS INTERNES ÉCRAN OLED (4 plots M2 face interne avant) ---
    color([0.20, 0.22, 0.24])
    translate([0, -box_d/2 + wall, oled_z])
    for (ox = [-oled_mount_w/2, oled_mount_w/2])
        for (oz = [-oled_mount_h/2, oled_mount_h/2])
            translate([ox, 0, oz])
                rotate([-90, 0, 0])
                boss(5.0, insert_m2_d, 5.5);
}

// =========================================================================
// PIÈCE 3 : COUVERCLE SUPÉRIEUR
// Fixations : 4 vis M3 coins + 4 clips/plots de maintien anneau LED + 2 plots micros
// =========================================================================
module titi_lid() {
    color([0.16, 0.18, 0.20])
    difference() {
        union() {
            // Plaque supérieure chanfreinée
            hull() {
                rounded_prism(box_w, box_d, lid_h - 3, corner_r);
                translate([0, 0, lid_h - 3]) rounded_prism(box_w - 4, box_d - 4, 3, corner_r - 2);
            }
            // Lèvre d'emboîtement inférieure
            translate([0, 0, -4])
                rounded_prism(box_w - 2*wall - 2*tolerance, box_d - 2*wall - 2*tolerance, 4, corner_r - wall);
        }

        // Évidement intérieur (logement LED / micros / bouton)
        translate([0, 0, -5])
            rounded_prism(box_w - 2*wall - 6, box_d - 2*wall - 6, lid_h - 2, corner_r - wall);

        // Gorge circulaire anneau LED WS2812B + diffuseur
        translate([0, 0, lid_h - diffuser_h - 0.1])
        difference() {
            cylinder(d=led_outer_d, h=diffuser_h + 2);
            cylinder(d=led_inner_d, h=diffuser_h + 3);
        }

        // Fente traversante sous le diffuseur pour laisser passer la lumière
        translate([0, 0, lid_h - 10])
        difference() {
            cylinder(d=led_outer_d - 3, h=12);
            cylinder(d=led_inner_d + 3, h=13);
        }

        // Trou central pour bouton Mute / Réveil manuel
        translate([0, 0, lid_h - 8])
            cylinder(d=button_d, h=12);

        // 2 trous coniques pour les micros (I2S / ReSpeaker)
        for (mx = [-20, 20])
            translate([mx, -12, lid_h - 8])
                cylinder(d=2.8, h=12);

        // 4 trous traversants pour vis M3 aux coins
        corner_positions()
            translate([0, 0, -6]) cylinder(d=3.4, h=lid_h + 4);
    }

    // --- 4 PLOTS DE MAINTIEN INTERNES POUR L'ANNEAU LED (face interne du couvercle) ---
    color([0.16, 0.18, 0.20])
    for (angle = [45, 135, 225, 315])
        rotate([0, 0, angle])
        translate([(led_outer_d + 4)/2, 0, lid_h - diffuser_h - 8])
            boss(6.0, insert_m2_d, 6.0);

    // --- 2 MINI-PLOTS DE FIXATION INTERNES POUR LES MICROS (vis M2 ou maintien) ---
    color([0.16, 0.18, 0.20])
    for (mx = [-20, 20])
        translate([mx, -12, lid_h - 10])
            difference() {
                cylinder(d=7.0, h=4.0);
                translate([0, 0, -0.1]) cylinder(d=3.2, h=4.2);
            }
}

// =========================================================================
// PIÈCE 4 : DIFFUSEUR OPTIQUE ANNEAU LED (PLA Blanc Translucide)
// =========================================================================
module titi_diffuser() {
    color([1.0, 0.72, 0.25, 0.9])
    difference() {
        cylinder(d=led_outer_d - tolerance, h=diffuser_h);
        translate([0, 0, -0.5])
            cylinder(d=led_inner_d + tolerance, h=diffuser_h + 1);
    }
}

// =========================================================================
// AFFICHAGE / EXPORT
// =========================================================================
if (part == "all") {
    titi_base();
    translate([0, 0, base_h + 4]) titi_body();
    translate([0, 0, base_h + body_h + 12]) titi_lid();
    translate([0, 0, base_h + body_h + 12 + lid_h - diffuser_h + 4]) titi_diffuser();
} else if (part == "base") {
    titi_base();
} else if (part == "body") {
    titi_body();
} else if (part == "lid") {
    titi_lid();
} else if (part == "diffuser") {
    titi_diffuser();
}
