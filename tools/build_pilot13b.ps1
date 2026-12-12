# Windows PowerShell 5.1. Separate the contributed artwork into reusable Qt layers.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.IO;
public class ShinyLayers {
    Bitmap facade;
    string target;
    void save(Bitmap b, string name) {
        b.Save(Path.Combine(target,name+".png"),ImageFormat.Png);
    }
    void room(string id,int x,int y,int w,int h,string outline) {
        var box = new Rectangle(x,y,w,h);
        using(var room = facade.Clone(box, PixelFormat.Format32bppArgb))
        using(var sprite = new Bitmap(w,h))
        using(var mask = new GraphicsPath()) {
            var points = Array.ConvertAll(outline.Split(' '), pair => {
                var xy = pair.Split(',');
                return new Point(int.Parse(xy[0])-x,int.Parse(xy[1])-y);
            });
            mask.AddPolygon(points);
            using(var g=Graphics.FromImage(sprite)) {
                g.SetClip(mask);
                g.DrawImageUnscaled(room,0,0);
            }
            using(var occupied=room.Clone(new Rectangle(0,0,w,h),PixelFormat.Format32bppArgb)) {
                using(var g=Graphics.FromImage(occupied)) {
                    g.FillPath(Brushes.MidnightBlue, mask);
                    using(var edge=new Pen(Color.FromArgb(18,23,52),2)) g.DrawPath(edge,mask);
                }
                save(occupied,"rooms/"+id);
            }
            // Reconstruct the empty bay, sampling the two sides of each scanline.
            // Keep props and lettering outside the character's silhouette unchanged.
            var bounds=Rectangle.Ceiling(mask.GetBounds());
            for(int j=bounds.Top;j<=bounds.Bottom;j++) {
                int left=w,right=0;
                for(int i=bounds.Left;i<=bounds.Right;i++)
                    if(sprite.GetPixel(i,j).A>0) {left=Math.Min(i,left);right=i;}
                if(left>right) continue;
                left=bounds.Left-2; right=bounds.Right+2;
                var a=room.GetPixel(left-1,j);
                var b=room.GetPixel(right+1,j);
                for(int i=left;i<=right;i++) {
                    float f=(i-left)/(float)(right-left);
                    room.SetPixel(i,j,Color.FromArgb((int)(a.R+(b.R-a.R)*f),
                        (int)(a.G+(b.G-a.G)*f),(int)(a.B+(b.B-a.B)*f)));
                }
            }
            // A recessed workstation behind the agent is visible during transfers.
            using(var g=Graphics.FromImage(room)) {
                int cx=bounds.Left+bounds.Width/2, cy=bounds.Bottom-23;
                int top=bounds.Top+2, baseY=bounds.Bottom-15;
                int half=bounds.Width/2-3;
                using(var dark=new SolidBrush(Color.FromArgb(9,19,48)))
                    g.FillRectangle(dark,cx-half,top,half*2,baseY-top);
                g.DrawRectangle(Pens.SlateBlue,cx-half,top,half*2,baseY-top);
                g.DrawLine(Pens.DeepSkyBlue,cx-half+3,top+3,cx+half-3,top+3);
                for(int i=0;i<4;i++)
                    g.FillRectangle(i==0 ? Brushes.SkyBlue : Brushes.SlateBlue,cx-half+5,top+9+5*i,half+i%3*4-4,2);
                g.FillRectangle(Brushes.MidnightBlue,cx-5,baseY+1,10,6);
                g.FillRectangle(Brushes.SlateBlue,cx-13,baseY+7,26,2);
            }
            save(room,"rooms/"+id+"-empty");
            using(var robot=sprite.Clone(bounds,PixelFormat.Format32bppArgb)) save(robot,"robots/"+id);
            using(var g=Graphics.FromImage(facade)) {
                g.CompositingMode=CompositingMode.SourceCopy;
                g.FillRectangle(Brushes.Transparent,box);
            }
            Console.WriteLine("{0} {1} {2} {3} {4}",id,bounds.X,bounds.Y,bounds.Width,bounds.Height);
        }
    }
    public void Build(string root) {
        target=Path.Combine(root,"assets/pilot13b");
        Directory.CreateDirectory(Path.Combine(target,"rooms"));
        Directory.CreateDirectory(Path.Combine(target,"robots"));
        using(var source=new Bitmap(Path.Combine(root,"design/shiny_hq_mockup.png"))) {
            facade=source.Clone(new Rectangle(270,62,966,704),PixelFormat.Format32bppArgb);
        }
        // Clean sky behind the live QML heading and the right edge.
        for(int y=0;y<68;y++)
            for(int x=0;x<470;x++) {
                var sky=facade.GetPixel(x,68);
                float k=Math.Min(1,(68-y)/18f);
                int tone=23-12*x/470;
                facade.SetPixel(x,y,Color.FromArgb((int)(tone*k+sky.R*(1-k)),
                    (int)((tone+3)*k+sky.G*(1-k)),(int)((tone+32)*k+sky.B*(1-k))));
            }
        for(int y=0;y<139;y++)
            for(int x=959;x<966;x++)
                facade.SetPixel(x,y,facade.GetPixel(958,y));
        room("knowledge",140,179,190,132,"228,259 232,257 233,250 241,245 255,244 265,246 272,255 276,257 275,268 269,273 275,278 273,284 267,282 263,290 263,301 254,302 251,298 246,302 239,301 240,291 234,286 230,287 226,279 230,273 234,272 228,267");
        room("core",420,171,226,135,"508,197 535,185 544,185 573,197 572,202 564,204 565,218 571,223 570,235 562,239 554,242 562,248 562,256 520,256 515,251 518,242 525,240 513,235 511,221 517,218 516,205 509,208 509,215 506,215");
        room("quality",746,179,177,132,"823,251 828,241 837,235 852,234 864,240 870,252 874,255 873,265 866,270 859,272 863,284 860,289 856,288 856,301 846,302 843,297 841,302 832,301 832,290 826,286 823,279 819,282 813,276 820,271 827,269 823,264");
        room("research",93,355,176,118,"168,426 173,423 178,413 186,408 201,406 212,411 218,421 222,424 218,436 208,442 213,452 210,459 206,458 205,468 195,468 193,463 189,469 181,468 180,463 175,465 160,455 159,432 172,436");
        room("education",302,351,171,122,"363,411 392,393 419,399 421,406 413,410 416,420 423,426 421,438 416,442 422,446 418,452 412,449 409,459 411,468 402,469 397,465 394,469 384,468 386,461 381,452 377,451 376,444 381,441 372,437 370,425 376,419 369,417");
        room("development",579,351,161,122,"598,419 604,405 614,398 631,397 642,402 650,414 654,426 650,432 645,435 648,445 641,445 637,453 638,467 628,468 625,464 623,468 614,467 614,459 606,455 604,443 611,434 603,433 599,429");
        room("security",768,351,154,122,"799,423 804,420 809,411 819,407 835,407 847,415 853,425 849,439 842,443 849,451 845,455 838,452 839,467 830,468 826,464 822,468 813,468 812,457 807,452 807,446 811,442 802,436");
        room("creative",100,526,168,130,"150,589 161,580 163,571 168,575 184,573 194,579 195,585 202,592 206,604 201,616 196,619 199,626 195,632 191,629 189,639 195,644 191,649 183,648 180,641 178,650 169,651 168,646 171,639 163,633 161,622 166,617 154,613 153,603 158,597 151,596");
        room("business",297,520,175,136,"359,594 364,584 375,578 393,578 403,583 411,597 410,607 402,613 414,615 417,620 413,623 404,619 399,631 401,642 392,644 387,639 383,645 373,644 372,633 365,629 368,619 375,614 367,610 360,605");
        room("data",583,520,164,136,"624,593 629,583 640,577 657,577 669,582 678,593 677,605 666,612 672,618 667,623 663,620 660,631 665,639 659,643 652,642 649,636 645,644 636,643 637,632 632,630 630,620 636,613 626,607 623,603");
        room("productivity",766,520,160,136,"797,593 801,590 807,580 819,577 832,578 842,584 850,595 850,605 843,611 835,614 842,624 837,629 832,624 832,634 838,641 828,643 823,637 818,644 812,644 811,633 807,627 807,618 813,614 801,609 797,603");
        save(facade,"structure");
        facade.Dispose();
    }
}
"@
([ShinyLayers]::new()).Build((Split-Path $PSScriptRoot -Parent))
