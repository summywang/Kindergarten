// 台語教材跨頁 template：一課 = 左右兩頁 A4
// 內容由 build.py 傳進來，這裡只管版面。要調設計，改下面這一區就好。

// ───────── 可以調的設計值 ─────────
#let ink        = rgb("#1f1a17")      // 字的顏色
#let accent     = rgb("#ee7b30")      // 課次圓圈
#let halo-width = 0.13                // 字外圍描邊的粗細（相對字級）；顏色由 build.py 配合每一課的底色

#let bold-width = 0.024                // 課文、拼音、注音加粗多少（相對字級）；0 = 字型原本的粗細

#let font-text  = "Iansui"            // 課文漢字、注音
#let font-title = "Chiron GoRound TC" // 標題漢字、課次
#let font-roman = "STIX Two Text"     // 羅馬拼音、聲調數字

#let size-text  = 44pt                // 課文漢字；太長的課會整課等比縮小
#let size-title = 54pt                // 標題漢字
#let ratio-roman  = 0.42              // 羅馬拼音 ÷ 漢字
#let ratio-zhuyin = 0.36              // 注音 ÷ 漢字

#let margin-outer  = 18mm             // 外側留白
#let margin-gutter = 22mm             // 靠中縫留白，字不會被裝訂吃掉
#let title-y  = 47mm                  // 標題漢字基線，從頁面上緣算
#let first-y  = 96mm                  // 第一行課文基線
#let line-gap = 41mm                  // 行距
#let lift-over = 6                     // 課文超過這個行數，右頁文字整塊上移一行，下方多留給插畫
// ───────────────────────────────

#let page-w = 210mm
#let page-h = 297mm

#let d = json(sys.inputs.data)
#let mode = sys.inputs.at("mode", default: "spread")   // spread | pages | text | background
#let bleed = float(sys.inputs.at("bleed", default: "0")) * 1mm

#set text(fill: ink, top-edge: "baseline", bottom-edge: "baseline", lang: "zh", region: "tw")

// 描邊用那一行後面的底色：halo 是左頁、右頁由上到下等分取的顏色。整行的描邊先畫完，字才疊上去，這樣不會蓋到隔壁的字
#let halo-at(side, y) = {
  let colors = d.at("halo", default: (("#ffffff",), ("#ffffff",))).at(side)
  rgb(colors.at(calc.clamp(int(y / page-h * colors.len()), 0, colors.len() - 1)))
}
#let haloed(size, halo, body) = text(fill: halo,
  stroke: (paint: halo, thickness: size * halo-width * 2, join: "round"), body)

// 字型只有一種粗細，所以用同色的細邊把筆畫加粗一點
#let bolder(size, body) = text(stroke: (paint: ink, thickness: size * bold-width, join: "round"), body)

// 注音的 ㄧ 橫排時要寫成直的，和課本一樣
#let zhuyin-char(c, size) = if c == "ㄧ" {
  // 字型裡的 ㄧ 是橫的：左緣 0.157、右緣 0.851、高度中心 0.358（單位 em），轉 90 度後置中
  // 先讓筆畫中心落在旋轉中心，再移到框的正中間
  box(width: size * 0.42, place(dx: size * 0.21, dy: -size * 0.358,
    rotate(90deg, origin: top + left, place(dx: -size * 0.504, dy: size * 0.358, c))))
} else { c }

#let roman-of(u, s) = text(font: font-roman, weight: 500, size: s * ratio-roman, u.tl)
#let zhuyin-of(u, s) = {
  let z = s * ratio-zhuyin
  set text(font: font-text, size: z)
  if u.nasal { box(width: z * 0.3, place(dy: -z * 0.12, text(size: z, "°"))) }
  u.zhuyin.clusters().map(c => zhuyin-char(c, z)).join()
  h(z * 0.04)
  text(font: font-roman, weight: 500, size: z * 0.72, baseline: -z * 0.5, str(u.tone))
}

// 每個單位佔的寬度：漢字看三排裡最寬的那排，標點和空格固定
#let unit-width(u, s, pitch) = {
  if u.kind == "han" {
    calc.max(s * pitch,
      measure(roman-of(u, s)).width + s * 0.16,
      measure(zhuyin-of(u, s)).width + s * 0.16)
  } else if u.kind == "gap" { s * 0.45 }
  else if u.text in ("（", "）") { s * 0.5 }
  else { s * 0.8 }
}
#let line-width(units, s, pitch) = units.map(u => unit-width(u, s, pitch)).sum(default: 0pt)

// 一行：三排各自對齊基線、每個字置中
#let line-of(units, s, font, weight, pitch, halo) = for pass in ("halo", "ink") {
  let x = 0pt
  for u in units {
    let w = unit-width(u, s, pitch)
    let put(dy, size, body, bold: true) = place(dx: x + (w - measure(body).width) / 2, dy: dy,
      if pass == "halo" { haloed(size, halo, body) } else if bold { bolder(size, body) } else { body })
    if u.kind == "han" {
      put(-s * 1.03, s * ratio-roman, roman-of(u, s))
      put(s * 0.50, s * ratio-zhuyin, zhuyin-of(u, s))
    }
    if u.kind != "gap" {
      put(0pt, s * if u.kind == "han" { 0.7 } else { 0.4 }, text(font: font, weight: weight, size: s, u.text),
        bold: weight < 700)          // 標題漢字本來就是粗體
    }
    x += w
  }
}

#let avail = page-w - margin-outer - margin-gutter
#let pitch-text = 1.27                // 字距（相對字級）
#let pitch-tight = 1.12               // 放不下時，字距最多收到這裡
#let pitch-title = 1.2

// 整課用同一個字級和字距。最長的一行放不下時，先收字距，再縮字
#let fit(lines, s, pitch, tight, room) = {
  let widest(p) = calc.max(..lines.map(l => line-width(l, s, p) / 1pt), 1) * 1pt
  if widest(pitch) <= room { return (s, pitch) }
  let p = pitch
  while p > tight and widest(p) > room { p -= 0.01 }
  (s * calc.min(1, room / widest(p)), p)
}

#let veil-of(lines, s, pitch, x, y) = if d.veil > 0 and lines.len() > 0 {
  let pad = 7mm
  let w = calc.max(..lines.map(l => line-width(l, s, pitch)))
  place(dx: x - pad, dy: y - s * 1.5 - pad,
    rect(width: w + 2 * pad, height: line-gap * (lines.len() - 1) + s * 2.15 + 2 * pad,
      radius: 9mm, fill: white.transparentize(100% - d.veil * 1%)))
}

#let text-block(lines, s, pitch, x, y, side) = {
  veil-of(lines, s, pitch, x, y)
  for (i, l) in lines.enumerate() {
    place(dx: x, dy: y + line-gap * i, line-of(l, s, font-text, 400, pitch, halo-at(side, y + line-gap * i)))
  }
}

#let badge-r = 12.5mm
#let title-block() = {
  let x = margin-outer + 2 * badge-r + 7mm
  let (s, pitch) = fit((d.title,), size-title, pitch-title, pitch-tight, page-w - x - margin-gutter)
  if d.veil > 0 {
    place(dx: margin-outer - 5mm, dy: title-y - s * 1.65,
      rect(width: x - margin-outer + line-width(d.title, s, pitch) + 10mm, height: s * 2.45,
        radius: 9mm, fill: white.transparentize(100% - d.veil * 1%)))
  }
  place(dx: margin-outer, dy: title-y - s * 0.37 - badge-r,
    circle(radius: badge-r, fill: accent, stroke: 1.2mm + white, inset: 0pt,
      align(center + horizon, text(font: font-title, weight: 700, size: 44pt, fill: white,
        top-edge: "bounds", bottom-edge: "bounds", str(d.number)))))
  place(dx: x, dy: title-y, line-of(d.title, s, font-title, 700, pitch, halo-at(0, title-y)))
}

// 背景：一張圖鋪滿兩頁；給兩張就左右各一
#let background() = {
  let w = 2 * page-w + 2 * bleed
  let h = page-h + 2 * bleed
  if d.background.len() == 1 {
    place(image(d.background.at(0), width: w, height: h, fit: "cover"))
  } else {
    for (i, b) in d.background.enumerate() {
      place(dx: i * w / 2, image(b, width: w / 2, height: h, fit: "cover"))
    }
  }
}

#let spread(bg: true) = context {
  if bg { background() }
  place(dx: bleed, dy: bleed, {
    let (s, pitch) = fit(d.left + d.right, size-text, pitch-text, pitch-tight, avail)
    title-block()
    text-block(d.left, s, pitch, margin-outer, first-y, 0)
    let lifted = d.left.len() + d.right.len() > lift-over
    text-block(d.right, s, pitch, page-w + margin-gutter, if lifted { first-y - line-gap } else { first-y },
      1)
  })
}

// 漫畫版：格子形狀、圖和每一句的位置都寫在課文檔的 comic 裡，單位 mm，左上角是 (0, 0)
#let comic(bg: true) = context {
  let c = d.comic
  let s = c.size * 1pt
  let mm(p) = (p.at(0) * 1mm, p.at(1) * 1mm)
  let lines = d.left + d.right
  let guide = c.at("guide", default: none)       // "text" = 看版型；"gpt" = 給 GPT 的格子圖
  // line 格線的顏色；gutter 格子之間的底色
  place(rect(width: 100%, height: 100%, stroke: none, fill: rgb(c.at("gutter", default: "#ffffff"))))
  place(dx: bleed, dy: bleed, {
    for (i, p) in c.panels.enumerate() {
      let xs = p.shape.map(q => q.at(0)); let ys = p.shape.map(q => q.at(1))
      let (x0, y0, w, h) = (calc.min(..xs), calc.min(..ys), calc.max(..xs) - calc.min(..xs), calc.max(..ys) - calc.min(..ys))
      if guide != none { place(polygon(fill: rgb("#cfe6f2"), stroke: none, ..p.shape.map(mm))) }
      else if bg and p.at("picture", default: none) != none {
        // 圖置中鋪滿格子，再切成格子的形狀
        place(dx: x0 * 1mm, dy: y0 * 1mm, polygon(stroke: none,
          fill: tiling(size: (w * 1mm, h * 1mm), relative: "self",
            image("/backgrounds/" + p.picture, width: w * 1mm, height: h * 1mm, fit: "cover")),
          ..p.shape.map(q => ((q.at(0) - x0) * 1mm, (q.at(1) - y0) * 1mm))))
      } else if bg {
        place(polygon(fill: rgb("#eaf4f9"), stroke: none, ..p.shape.map(mm)))      // 還沒有圖的格子
      }
      if guide != none { for t in p.quiet {
        place(dx: t.at(0) * 1mm, dy: t.at(1) * 1mm, rect(width: t.at(2) * 1mm, height: t.at(3) * 1mm,
          radius: 4mm, fill: white.transparentize(15%)))
      } }
      if guide == "gpt" {
        place(dx: p.label.at(0) * 1mm - 14mm, dy: p.label.at(1) * 1mm - 14mm, circle(radius: 14mm, fill: accent,
          align(center + horizon, text(font: font-title, weight: 700, size: 50pt, fill: white,
            top-edge: "bounds", bottom-edge: "bounds", str(i + 1)))))
      }
    }
    for p in c.panels {
      place(polygon(fill: none, stroke: (paint: rgb(c.at("line", default: "#1f1a17")), thickness: 1mm, join: "miter"), ..p.shape.map(mm)))
    }
    if guide != "gpt" {
      let halo(i) = rgb(c.panels.at(i).at("halo", default: "#ffffff"))
      let tx = c.title.at(0) * 1mm; let ty = c.title.at(1) * 1mm; let ts = c.title-size * 1pt
      place(dx: tx, dy: ty - ts * 0.37 - badge-r, circle(radius: badge-r, fill: accent, stroke: 1.2mm + white, inset: 0pt,
        align(center + horizon, text(font: font-title, weight: 700, size: 44pt, fill: white,
          top-edge: "bounds", bottom-edge: "bounds", str(d.number)))))
      place(dx: tx + 2 * badge-r + 7mm, dy: ty, line-of(d.title, ts, font-title, 700, pitch-title, halo(0)))
      for (i, p) in c.panels.enumerate() {
        // rows 是每一排幾個單位（字和標點都算），不寫就一排到底
        let units = lines.at(i); let start = 0
        let rows = p.at("rows", default: (units.len(),))
        for (j, n) in rows.enumerate() {
          place(dx: p.text.at(0) * 1mm, dy: (p.text.at(1) + j * c.row-gap) * 1mm,
            line-of(units.slice(start, calc.min(start + n, units.len())), s, font-text, 400, pitch-text, halo(i)))
          start += n
        }
      }
    }
  })
}

#let spread = if d.at("comic", default: none) != none { comic } else { spread }

#set document(title: "第" + str(d.number) + "課 " + d.title.map(u => u.at("text", default: "")).join())
#if mode == "pages" {
  set page(width: page-w + 2 * bleed, height: page-h + 2 * bleed, margin: 0pt)
  place(box(width: 100%, height: 100%, clip: true, spread()))
  pagebreak()
  place(box(width: 100%, height: 100%, clip: true, place(dx: -page-w, spread())))
} else {
  set page(width: 2 * page-w + 2 * bleed, height: page-h + 2 * bleed, margin: 0pt,
    fill: if mode == "text" { none } else { white })
  if mode == "background" { background() } else { spread(bg: mode != "text") }
}
