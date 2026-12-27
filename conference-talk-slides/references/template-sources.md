# Where the six templates come from · 六套模板的来源与许可

The [MIT notice](../assets/templates/LICENSE) covers the six **current** POTX templates and their generator. Keep the copyright and permission notice with copies or substantial portions. An identical notice is in each template’s document properties. It does not cover a paper figure or an event logo you insert.

本页记录这六套模板的制作方法。当前版本的模板和生成代码沿用项目的 [MIT 许可](../assets/templates/LICENSE)。分发副本或实质性部分时请保留版权及许可声明。每个 POTX 的文档属性也写入了完整声明。插入的论文原图、会标或其他第三方内容各有自己的授权条件。

| Preset | Artwork generated in [template_art.py](../tools/template_art.py) | 设计与来源 |
| --- | --- | --- |
| [tideline](../assets/templates/tideline.potx) | Layered ridges, reflected light and a river | 汀线。多频曲线生成山脊，原生路径绘制岸线和波纹。 |
| [dusk](../assets/templates/dusk.potx) | Sunset, banks and a violet gradient | 江映。渐变、圆形和多层山脊组成落日水面。 |
| [aperture](../assets/templates/aperture.potx) | Concentric rings, graduations and nine shutter blades | 光阑。同心圆、刻度和旋转叶片组成光学镜头。 |
| [folio](../assets/templates/folio.potx) | A fan of twelve curved leaves | 书页。贝塞尔曲线与渐变生成纸页和书脊。 |
| [meridian](../assets/templates/meridian.potx) | A projected wireframe surface | 经纬。对采样曲面投影，绘制网格与三个示意点。 |
| [margin](../assets/templates/margin.potx) | Six layered page folds | 白序。六条自由曲线组成叠层页角。 |

## Audit trail · 审核记录

The previous trial package contained four cover JPEGs and a single chart PNG used three times. The files, image metadata and accompanying material did not establish redistribution terms for the artwork or masters. Those binaries were retired. The generator constructs the complete package, including master, layouts, theme, sample tables and workbooks, without reading an existing Office template or downloading assets.

前一版的汀线、江映、光阑和书页使用了四张封面 JPG。江映、经纬和白序共用一张 PNG 示例图。文件、图片元数据和随附材料未提供足以核验的素材与母版再分发依据。本版从代码构造整个文件，不沿用旧母版、图片、缩略图、打印设置或旧工作簿。

- [build_templates.py](../tools/build_templates.py) defines the native layout and theme. 各模板含 9 种原生版式和 9 页示例。制稿脚本还通过通用正文版式支持 5 种扩展布局。
- [template_samples.py](../tools/template_samples.py) defines the synthetic data. 三组各 20 条记录，错位数为 4、2、1。示意数据与论文、患者或实际实验无关。模板内的两个工作簿只含自行生成的数据和结构。
- Text specifies font families, including Arial, Microsoft YaHei and SimSun. No font file is bundled. 字体名称仅作显示偏好，实际外观取决于本机可用字体。所有装饰图形都是 PowerPoint 对象，模板中没有嵌入字体、图片或外链。

## Rebuild offline · 离线重建

From the skill directory with Python 3.10+ and the standard library, compare every archive entry or build a fresh directory. 在技能目录中执行。第一条只检查，第二条只写入此前不存在的新目录。

```bash
python3 -B -S tools/build_templates.py --check
python3 -B -S tools/build_templates.py --output rebuilt-templates
```

[Using the presets · 使用预设](presets.md) · [MIT license text · 许可正文](https://opensource.org/license/mit)
