"""Reproducible, original pixel art for the desktop. Requires only the UI's Qt.

No reference image is sampled, embedded or downloaded. All coordinates are
integer pixels, with antialiasing disabled. PNGs are committed runtime assets;
this generator is never needed at application startup.
"""
from pathlib import Path
import json
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QImage, QPainter, QColor, QPolygon

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/pilot10b'
COLORS = dict(knowledge='#68cada', core='#aa95df', quality='#71ccba',
              research='#b69bdb', education='#8aafe6', development='#6cbfdf',
              security='#d792af', creative='#c29cde', business='#d5b47b',
              data='#70cbdc', productivity='#82cdbb')
POSES = ['idle', 'planning', 'processing', 'retrieving', 'delivery', 'reviewing',
         'correcting', 'completed', 'paused', 'error', 'attention', 'planned']


class Art:
    def __init__(self, w, h):
        self.image = QImage(w, h, QImage.Format_ARGB32)
        self.image.fill(Qt.transparent)
        self.p = QPainter(self.image)
        self.p.setRenderHint(QPainter.Antialiasing, False)

    def rect(self, x, y, w, h, c):
        self.p.fillRect(int(x), int(y), int(w), int(h), QColor(c))

    def poly(self, points, c):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(c))
        self.p.drawPolygon(QPolygon([QPoint(int(x), int(y)) for x, y in points]))

    def line(self, x, y, xx, yy, c, w=1):
        from PySide6.QtGui import QPen
        self.p.setPen(QPen(QColor(c), w))
        self.p.drawLine(int(x), int(y), int(xx), int(yy))

    def panel(self, x, y, w, h, fill='#12253d', edge='#486084'):
        self.rect(x, y, w, h, edge)
        self.rect(x+2, y+2, w-4, h-4, fill)

    def book(self, x, y, w=8, h=23, c='#7d88b6'):
        self.rect(x, y, w, h, '#0c192b')
        self.rect(x+1, y+1, w-2, h-2, c)
        self.rect(x+2, y+3, 2, h-6, '#bac4d5')
        self.rect(x+2, y+h-6, w-4, 2, '#2a385b')

    def plant(self, x, y, size=1):
        self.p.save(); self.p.translate(x, y); self.p.scale(size, size)
        self.poly([(0,0),(16,0),(13,15),(3,15)], '#647d98')
        self.rect(2, 2, 12, 3, '#b2c5d0')
        for dx, dy in [(-12,-20),(13,-27),(-10,-33),(9,-40)]:
            self.line(8,0,8+dx,dy,'#32666d',3)
            self.poly([(8+dx,dy),(8+dx+9,dy+4),(8+dx+5,dy+12),(8+dx-3,dy+7)], '#4f948b')
            self.rect(8+dx,dy+3,3,5,'#78b6a0')
        self.p.restore()

    def screen(self, x, y, w, h, tint, style='code'):
        self.panel(x,y,w,h,'#0b1b31','#566987')
        self.rect(x+3,y+3,w-6,2,tint)
        self.rect(x+w//2-2,y+h,4,8,'#68839a')
        self.rect(x+w//2-10,y+h+7,20,3,'#405572')
        if style == 'chart':
            for i in range(5):
                ht=5+(i*7)%max(6,h-12)
                self.rect(x+6+i*(w-12)//5,y+h-6-ht,4,ht,tint)
        elif style == 'grid':
            for dx in range(7,w-7,12):
                for dy in range(9,h-7,9): self.panel(x+dx,y+dy,8,5,'#2b4961',tint)
        else:
            for i in range(4):
                self.rect(x+6,y+10+i*6,3,2,'#a297cf')
                self.rect(x+12,y+10+i*6,max(3,(w-20)*(4-i%3)//5),2,tint if i%2 else '#52769a')

    def save(self, name):
        self.p.end()
        path=OUT/name; path.parent.mkdir(parents=True,exist_ok=True)
        if not self.image.save(str(path)): raise RuntimeError(path)


def shell():
    a=Art(1000,650)
    for i in range(24):
        x=i*44; h=32+(i*23)%74
        a.rect(x,125-h,30,h,'#101d32')
        for y in range(132-h,122,12):
            for dx in (6,18): a.rect(x+dx,y,3,4,'#263654' if i%3 else '#2d3d62')
    # Continuous structural silhouette, stepped roof, side walls and central lift.
    a.poly([(25,132),(66,112),(933,112),(977,132),(977,601),(943,630),(57,630),(25,601)],'#101c32')
    for x in (23,968):
        a.rect(x,138,9,466,'#3e536e'); a.rect(x+3,145,2,448,'#4a91ae')
        for y in (192,361,526): a.rect(x-2,y,12,22,'#9f8d7b')
    for y in (284,450,616):
        a.poly([(27,y-16),(971,y-16),(992,y),(955,y+21),(46,y+21),(7,y)],'#172840')
        a.poly([(27,y-16),(971,y-16),(958,y-5),(42,y-5)],'#50627f')
        a.line(43,y-5,959,y-5,'#a2b1ca',2)
        a.line(40,y+14,961,y+14,'#5596ad',3)
        for x in range(50,960,36): a.rect(x,y+1,18,5,'#304263')
        a.line(54,y+20,947,y+20,'#34405f',2)
    # Lift remains architectural; no animated movement or invented transfers.
    for y in (303,468):
        a.panel(487,y,26,141,'#122f48','#4e6684')
        a.rect(493,y+5,3,118,'#4f98ae'); a.rect(505,y+5,2,118,'#6c72aa')
        for dy in range(12,126,23): a.rect(493,y+dy,15,2,'#3e5779')
        a.poly([(482,y+124),(518,y+124),(526,y+137),(474,y+137)],'#74839c')
        a.rect(482,y+137,36,4,'#7e74ae')
    # Rooftop deck, restrained light channels, aerials, dish, gardens.
    a.poly([(56,119),(204,91),(386,91),(419,72),(581,72),(614,91),(796,91),(944,119),(976,135),(944,145),(790,112),(610,112),(580,98),(420,98),(390,112),(210,112),(56,145),(24,135)],'#3d4c6c')
    a.line(64,129,211,101,'#6c78a9',3); a.line(789,101,939,129,'#6c78a9',3)
    a.line(214,102,385,102,'#629fb8',2); a.line(615,102,786,102,'#629fb8',2)
    for x in (86,915):
        a.rect(x,58,4,53,'#6d84a3'); a.rect(x-2,55,8,7,'#95c4d7')
        a.rect(x+1,74,2,26,'#5198ac')
    a.poly([(835,49),(862,68),(854,83),(824,66)],'#8790b4')
    a.poly([(833,52),(858,69),(851,77),(829,65)],'#3d4169')
    a.line(846,67,864,48,'#a4a7c3',3); a.rect(861,44,6,6,'#af9ed3')
    a.poly([(844,77),(850,77),(856,103),(834,103)],'#4f607e')
    for x in (155,755): a.plant(x,94,.7)
    # Rooftop identity plaque; the actual star SVG is composed separately by QML.
    a.poly([(407,48),(419,38),(581,38),(593,48),(593,90),(581,100),(419,100),(407,90)],'#66749c')
    a.poly([(411,50),(421,42),(579,42),(589,50),(589,88),(579,96),(421,96),(411,88)],'#151f3a')
    a.rect(428,96,144,3,'#8f83bf')
    for x in (352,630):
        a.rect(x,49,6,42,'#364866'); a.rect(x+2,41,2,24,'#6d98b6')
        a.rect(x+1,39,4,4,'#b4a0d7')
    for x in (17,963): a.plant(x,615,.8)
    a.poly([(440,632),(500,611),(560,632),(500,648)],'#3b5273')
    a.poly([(460,632),(500,617),(540,632),(500,642)],'#1b314b')
    a.line(461,632,500,618,'#70adbd',2)
    a.save('building.png')


def room(area, tint):
    w=260 if area in ('knowledge','core','quality') else 215
    a=Art(w,143)
    a.poly([(0,17),(w-12,17),(w,29),(w,127),(w-12,139),(0,139)],'#31435f')
    a.rect(3,21,w-17,94,'#17283f')
    for x in range(11,w-16,24):
        a.rect(x,25,1,77,'#253950'); a.rect(x,27,12,2,'#2b3e57')
    a.rect(5,23,w-21,3,'#53647c'); a.rect(10,27,34,2,'#bca58d')
    a.poly([(4,114),(w-13,114),(w-2,129),(w-13,138),(4,138)],'#3a4c65')
    for x in range(12,w,27): a.line(x,115,x-14,136,'#53627a')
    a.line(3,126,w-8,126,'#56647e')
    a.rect(w-14,24,4,96,'#68788f'); a.rect(w-9,35,2,68,tint)
    # Different furniture layouts and instruments, rather than shared recoloring.
    if area in ('knowledge','research'):
        for x in (12,44):
            a.panel(x,35,29,66,'#17233c','#586078')
            for shelf in (42,67):
                for i in range(3): a.book(x+4+i*7,shelf,6,19,('#827ba8','#6096a5','#b69a7e')[i])
                a.rect(x+2,shelf+20,25,3,'#7b7e98')
        a.screen(w-83,45,48,35,tint,'grid' if area=='knowledge' else 'code')
        if area=='research':
            a.panel(82,35,41,37,'#273953','#797b9e')
            for xx, yy in ((89,42),(107,46),(98,58)): a.rect(xx,yy,8,5,'#b5bfd2')
            a.line(93,46,100,59,'#8e80b3')
        else:
            for i in range(3): a.book(85+i*8,77,7,24,'#7c9ea9')
    elif area=='core':
        a.screen(18,36,64,50,tint,'grid'); a.screen(w-89,36,64,50,'#77bfd3','code')
        a.panel(94,31,64,29,'#1c2944','#776c9d')
        for xx in (103,125,147):
            a.rect(xx,42,5,5,tint); a.line(106,48,127,53,'#657899')
    elif area=='quality':
        a.screen(16,34,70,51,tint,'grid')
        a.panel(w-88,37,47,53,'#758d9f','#b1bece')
        for dy in (48,61,74):
            a.line(w-82,dy,w-79,dy+3,'#164b52',2); a.line(w-79,dy+3,w-74,dy-4,'#164b52',2)
            a.rect(w-70,dy,23,2,'#395169')
    elif area=='education':
        a.panel(13,33,115,44,'#1c3449','#7084a1')
        a.line(24,61,45,43,'#7babc0',2); a.line(45,43,67,62,'#7babc0',2)
        for i in range(3): a.rect(78,43+i*9,34-i*5,2,'#9cafd3')
        for i in range(4): a.book(w-66+i*8,62,7,25,'#808fab')
    elif area=='development':
        a.screen(12,35,70,43,tint); a.screen(88,39,47,36,'#9c8ed1')
        a.panel(w-56,48,32,53,'#16273b','#657994')
        for yy in (55,69,83):
            a.rect(w-51,yy,21,7,'#314963'); a.rect(w-34,yy+2,3,3,'#70b4ba')
    elif area=='security':
        a.screen(14,34,91,51,tint,'grid')
        a.panel(w-78,43,50,59,'#233550','#73829b')
        a.poly([(w-67,54),(w-42,54),(w-44,77),(w-55,87),(w-65,77)],'#866780')
        a.panel(w-60,61,11,12,'#26354c','#c0a2bd')
    elif area=='creative':
        a.panel(16,34,53,55,'#b4bfd1','#777895')
        a.poly([(23,75),(38,46),(61,76)],'#777ba8'); a.rect(43,42,11,9,'#93bfc8')
        a.screen(80,42,52,36,tint,'grid')
        for i in range(4): a.rect(w-59+i*6,67,4,15,('#7999b5','#ba9f80','#9a7baf','#6eaa9e')[i])
        a.panel(w-62,79,29,15,'#4c5c79','#8496b0')
    elif area=='business':
        a.screen(12,35,77,47,tint,'chart')
        a.panel(w-84,37,54,36,'#263a50','#6d7a92')
        for yy in (47,57): a.rect(w-76,yy,36,3,'#a4afc0')
        a.rect(w-64,83,32,18,'#816c68'); a.rect(w-55,79,13,4,'#b6a699')
    elif area=='data':
        a.screen(12,34,73,48,tint,'chart'); a.screen(94,39,61,39,'#a99bd4','code')
        for yy in (84,91,98): a.panel(w-51,yy,24,6,'#405b72','#8ba7b3')
    elif area=='productivity':
        a.panel(14,34,73,47,'#294152','#7d93a3')
        for dx in range(22,79,16):
            for dy in range(44,75,12): a.rect(dx,dy,10,7,'#80a69f' if dx<40 else '#586f8c')
        a.panel(111,34,32,32,'#b1c2cd','#657d96')
        a.line(127,39,127,50,'#243b54',2); a.line(127,50,136,54,'#243b54',2)
        a.panel(w-60,76,33,22,'#728b9a','#a7b5c3')
        for yy in (80,86,92): a.rect(w-56,yy,22,2,'#304c60')
    # Physical desks with beveled tops, cable trunking, drawers, keyboard and cup.
    a.poly([(13,95),(w-30,95),(w-20,104),(18,104)],'#8a91a9')
    a.rect(18,104,w-39,5,'#5d6a86')
    for x in (21,w-42):
        a.rect(x,109,8,17,'#23354e'); a.rect(x,109,2,17,'#7d8aa0')
    a.rect(31,109,24,15,'#40516b'); a.rect(35,113,16,2,'#73829d')
    a.panel(w-84,97,26,6,'#53617f','#a7b1c5')
    for dx in range(0,21,5): a.rect(w-81+dx,99,2,1,'#263e58')
    a.rect(w-40,88,7,8,'#b0bdcc'); a.rect(w-33,90,3,4,'#7e9bab')
    if area=='core':
        a.poly([(86,101),(169,101),(183,110),(164,128),(103,128),(79,112)],'#414e78')
        a.poly([(87,99),(169,99),(180,106),(164,113),(100,113),(81,106)],'#8296b7')
        a.line(101,114,162,114,tint,2)
        a.panel(116,117,31,9,'#263857','#9292c0')
        for xx in (121,129,137): a.rect(xx,120,4,3,tint)
    a.plant(w-24,112,.45)
    # Railings frame the foreground but do not obstruct the robot.
    for x in (3,w-18):
        a.rect(x,116,3,21,'#8c9db4'); a.rect(x+1,117,1,17,tint)
    a.line(4,118,39,118,'#95a4bb',2); a.line(w-48,118,w-17,118,'#95a4bb',2)
    a.rect(3,138,w-16,3,'#5f718e')
    a.save(f'rooms/{area}.png')


def robot(area,tint):
    a=Art(64*4,80*len(POSES))
    for row,pose in enumerate(POSES):
        for frame in range(4):
            a.p.save(); a.p.translate(frame*64,row*80)
            r=a.rect; p=a.poly
            r(16,71,34,3,'#132033'); r(22,74,22,2,'#132033')
            # Idle has only a rare eyelid movement, not a working gesture.
            bob = -1 if pose in ('planning','completed','delivery') and frame in (1,2) else 0
            a.p.translate(0,bob)
            for x in (22,37):
                r(x,60,7,10,'#6f7e9c'); r(x-2,68,12,4,'#b9c9da'); r(x-2,72,12,2,'#344965')
            p([(22,42),(43,42),(47,48),(44,61),(38,65),(25,63),(19,55)],'#34465f')
            p([(23,43),(42,43),(44,49),(41,60),(27,61),(22,55)],'#bfccd9')
            r(26,45,13,4,'#edf0ed'); r(27,52,12,6,tint); r(31,54,4,2,'#35465c')
            # Shoulder and hand poses are different for each backend phase.
            hand_y=53
            if pose=='processing': hand_y=55+(frame%2)*2
            if pose in ('retrieving','reviewing','correcting'): hand_y=48+(frame%2)*2
            if pose in ('delivery','completed'): hand_y=49-frame*2
            if pose=='paused': hand_y=57
            for x in (14,45):
                r(x,44,7,12,'#6e819b'); r(x+1,45,5,6,'#d3dbe2')
                r(x-1,hand_y,8,6,'#d7e2e8'); r(x,hand_y+5,6,2,'#667d98')
            # Chunky bevels and separate head silhouettes for coherent siblings.
            left=16 if area not in ('security','business') else 18
            right=49 if area not in ('research','education') else 47
            p([(left+5,16),(right-5,16),(right,21),(right,37),(right-5,43),(left+5,43),(left,38),(left,22)],'#526580')
            p([(left+5,14),(right-5,14),(right,20),(right-1,35),(right-5,40),(left+5,40),(left,35),(left,21)],'#c6d5df')
            r(left+5,16,right-left-10,3,'#eff0ed')
            p([(21,23),(43,23),(46,26),(46,33),(41,37),(22,37),(18,33),(18,27)],'#0b2235')
            blink = pose=='idle' and frame==3
            eye='#e2b67a' if area in ('research','business','quality') else '#88d8e2'
            if pose=='error': eye='#ec969d'
            for x in (24,37):
                r(x,27 if not blink else 30,5,5 if not blink else 1,eye)
                if not blink: r(x+1,28,2,2,'#e4f1ed')
            r(31,34,4,1,'#5b94a6')
            # Department identity, including meaningful silhouette/accessory changes.
            if area=='core':
                r(31,5,3,10,'#a8bed3'); r(28,3,9,5,tint)
                r(12,25,5,10,'#8597b6'); r(48,25,5,10,'#8597b6')
                p([(21,44),(43,44),(40,49),(24,49)],tint)
            elif area=='quality':
                a.panel(44,45,15,19,'#7c9ba5','#d9e2df')
                for yy in (50,55,60): r(47,yy,8,2,'#34586b')
                a.panel(7,36,13,13,'#204457','#bbd3d4'); r(11,49,4,8,'#a7bbc7')
            elif area=='research':
                for xx in (21,35): a.panel(xx,25,12,10,'#172d40','#d2b681')
                r(26,29,3,3,eye); r(39,29,3,3,eye); r(32,28,4,2,'#d2b681')
                a.book(9,47,12,20,'#9983ba'); a.book(47,51,9,17,'#82a6b2')
            elif area=='education':
                p([(12,13),(32,5),(53,13),(32,22)],'#7777ad')
                r(21,16,23,5,'#444b78'); r(50,14,2,15,'#d0b989'); r(48,27,5,5,'#d0b989')
                a.book(45,48,12,18,'#85a9ce')
            elif area=='development':
                r(19,10,26,4,'#778da8'); r(14,14,6,21,'#889fbb'); r(45,14,6,21,'#889fbb')
                r(12,24,7,13,tint); r(46,24,7,13,tint)
                a.line(50,35,43,40,'#a8c4d2',2); r(40,39,6,3,'#829ab7')
            elif area=='security':
                p([(14,18),(20,11),(44,11),(50,18)],'#7f889e'); r(29,12,6,7,tint)
                p([(42,46),(55,42),(62,48),(59,62),(51,69),(43,60)],'#d1b8ce')
                p([(45,48),(55,46),(59,49),(56,60),(51,64),(46,58)],'#775f85')
                r(50,51,5,8,'#ead6df')
            elif area=='creative':
                p([(13,19),(17,12),(37,9),(49,15),(47,20)],'#9b78af'); r(33,6,4,5,'#b9a0d0')
                a.panel(41,47,19,16,'#3f5573','#a5bdd0'); a.line(46,58,54,51,tint,2)
                a.line(12,44,17,58,'#e0c49b',2)
            elif area=='business':
                p([(29,45),(35,45),(33,49),(36,57),(31,61),(28,56),(31,49)],'#d1ad7b')
                a.panel(44,53,18,16,'#625c66','#ab9c93'); a.panel(49,49,8,5,'#203247','#b0a29a')
                r(52,59,3,3,'#d6bc8d')
            elif area=='data':
                r(16,20,32,4,'#6d8ba9'); a.panel(35,24,14,12,'#143246','#75becb'); r(39,28,5,4,'#b3e5e4')
                a.panel(44,47,17,20,'#1b3950','#afc8d7')
                for i in range(3): r(47+i*4,60-i*3,2,4+i*3,tint)
            elif area=='productivity':
                a.panel(9,17,14,14,'#bfd4da','#617b96'); a.line(16,20,16,24,'#24475b',2); a.line(16,24,20,26,'#24475b',2)
                a.panel(43,47,17,21,'#bac9cc','#6a8c9e')
                for yy in (53,59,65): r(47,yy,3,2,tint); r(52,yy,5,1,'#455f77')
            elif area=='knowledge':
                r(19,13,26,5,'#859fb2'); r(23,11,18,3,'#c2d0db')
                a.book(8,47,12,21,'#719fae'); a.book(45,48,11,20,'#a192b6')
                r(29,47,6,10,'#92a7bc'); r(30,49,4,3,'#dce5e4')
            # Phase props are functional metaphors, never counters or fake content.
            if pose=='planning':
                a.panel(21,53,27,13,'#284361','#a7bdd3')
                for i in range(3): r(25+i*8,57+(frame+i)%2*3,4,3,tint)
            elif pose=='processing':
                a.panel(20,51,26,16,'#1b3349','#a0b8cd'); r(24,55,17,2,tint)
                p([(18,67),(47,67),(50,71),(16,71)],'#b7c5d5')
                r(22+(frame%2)*10,68,7,2,'#6d809c')
            elif pose=='retrieving':
                p([(17,49),(31,52),(32,68),(17,64)],'#d8dbd9'); p([(32,52),(48,49),(48,64),(32,68)],'#b0c2d0')
                a.line(33+frame*3,53,33+frame*3,64,'#6d8ba8')
                for yy in (55,59): r(20,yy,8,1,'#6f8aa2')
            elif pose in ('delivery','completed'):
                a.panel(42,42-frame*2,17,21,'#c7ddd9','#77abaf')
                a.line(46,51-frame*2,49,55-frame*2,'#315e66',2); a.line(49,55-frame*2,55,47-frame*2,'#315e66',2)
            elif pose=='reviewing':
                a.panel(19,52,29,16,'#bccbd3','#6e97a6')
                a.panel(20+frame*5,48,12,12,'#264c61','#c3e1df'); r(26+frame*5,60,3,7,'#91b6c0')
            elif pose=='correcting':
                a.panel(20,53,28,15,'#c5d1d7','#859db6')
                for yy in (57,61,65): r(24,yy,18,1,'#64819a')
                a.line(29+frame*3,60,36+frame*3,48,'#c9acd6',3)
            elif pose=='paused':
                r(28,52,3,7,'#c6b28b'); r(34,52,3,7,'#c6b28b')
            elif pose=='error':
                p([(32,46),(40,59),(24,59)],'#d1959d' if frame%2 else '#a87c90'); r(31,50,2,4,'#29344e'); r(31,56,2,1,'#29344e')
            elif pose=='attention':
                r(30,51,4,6,'#d1b487'); r(30,59,4,2,'#d1b487')
            elif pose=='planned':
                a.panel(43,49,15,18,'#b7c4d8','#9186b8')
                for yy in (53,57,61): r(46,yy,9,1,'#4f607e')
            a.p.restore()
    a.save(f'robots/{area}.png')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    shell()
    for area,tint in COLORS.items(): room(area,tint); robot(area,tint)
    manifest={'version':1,'license':'Original Shiny HQ procedural artwork; no external images.',
              'frameWidth':64,'frameHeight':80,'frames':4,'poses':POSES,'departments':list(COLORS)}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f'Generated 23 PNGs and manifest in {OUT}')


if __name__=='__main__': main()
