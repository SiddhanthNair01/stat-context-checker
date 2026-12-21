from src.charts import chart_flags, guess_mime, lie_factor, read_image

for name in ["truncated_bar.png", "text_screenshot.png"]:
    path = f"data/gold/charts/{name}"
    reading = read_image(open(path, "rb").read(), guess_mime(path))
    print(f"\n===== {name} =====")
    print("kind:", reading.kind)
    print("text:", reading.text[:300])
    if reading.chart:
        c = reading.chart
        print(f"chart: {c.chart_type}, y-axis {c.y_axis_min}-{c.y_axis_max}, points {[(p.label, p.value) for p in c.points]}")
        print("lie factor:", lie_factor(c))
        for f in chart_flags(c):
            print("  FLAG:", f["message"])