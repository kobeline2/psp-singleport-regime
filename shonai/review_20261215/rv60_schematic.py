# rv60_schematic.py -- schematic of the HYPOTHESISED deposition tendency for the two-gyre and single-gyre
# patterns. Zone positions follow fig_cfd_bed_shear.png and fig_exp_speed_classes.png; no sediment was used.
import sys, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Polygon, FancyArrowPatch
plt.rcParams['font.family'] = ['Yu Gothic', 'MS Gothic', 'sans-serif']; plt.rcParams['font.size'] = 10
LX, LY = 2.952, 1.962
HI, LO, AC = '#d1603d', '#4b6cb0', '#7a4fa3'
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), constrained_layout=True)

def base(ax, ttl):
    ax.set_xlim(-0.15, LX + 0.05); ax.set_ylim(-0.05, LY + 0.05); ax.set_aspect('equal')
    ax.add_patch(Polygon([[0, 0], [LX, 0], [LX, LY], [0, LY]], fill=False, lw=2))
    ax.plot([0, 0], [LY/2 - 0.055, LY/2 + 0.055], color='k', lw=6); ax.text(-0.14, LY/2 + 0.1, 'ポート')
    ax.set_title(ttl); ax.set_xlabel('x [m]'); ax.set_ylabel('y [m]')

def arc(ax, p, q, rad):
    ax.add_patch(FancyArrowPatch(p, q, connectionstyle=f'arc3,rad={rad}', arrowstyle='-|>', mutation_scale=14, color='0.35', lw=1.4))

ax = axs[0]; base(ax, '二渦（形成前，浅い水深）')
ax.add_patch(Polygon([[0, 0.93], [2.5, 0.75], [2.5, 1.21], [0, 1.03]], color=HI, alpha=0.55))
ax.add_patch(Polygon([[2.5, 0.3], [2.9, 0.3], [2.9, 1.66], [2.5, 1.66]], color=HI, alpha=0.3))
for yc in (0.45, 1.51):
    ax.add_patch(Ellipse((1.5, yc), 0.7, 0.28, color=AC, alpha=0.5))
    ax.add_patch(Ellipse((0.25, yc), 0.42, 0.6, color=LO, alpha=0.5))
arc(ax, (2.6, 1.3), (0.7, 1.75), 0.25); arc(ax, (0.7, 1.75), (0.6, 1.2), 0.5)
arc(ax, (2.6, 0.66), (0.7, 0.21), -0.25); arc(ax, (0.7, 0.21), (0.6, 0.76), -0.5)
ax.text(1.0, 0.99, '噴流の経路：底面せん断が大きい', ha='left', va='center')
ax.text(1.5, 0.45, '渦の中心', ha='center', va='center'); ax.text(1.5, 1.51, '渦の中心', ha='center', va='center')
ax.text(0.25, 0.08, 'ポート側の隅', ha='center'); ax.text(0.25, 1.84, 'ポート側の隅', ha='center')

ax = axs[1]; base(ax, '単一渦（形成後）')
ax.add_patch(Polygon([[0, 0.93], [0.6, 1.0], [1.25, 1.5], [1.6, 1.86], [1.2, 1.86], [0.55, 1.15], [0, 1.03]], color=HI, alpha=0.55))
ax.add_patch(Polygon([[1.2, 1.7], [2.75, 1.7], [2.75, 0.25], [1.0, 0.25], [1.0, 0.1], [2.9, 0.1], [2.9, 1.86], [1.2, 1.86]], color=HI, alpha=0.3))
ax.add_patch(Ellipse((1.9, 1.0), 0.75, 0.6, color=AC, alpha=0.5))
ax.add_patch(Ellipse((0.42, 0.4), 0.7, 0.62, color=LO, alpha=0.5))
ax.add_patch(Ellipse((0.42, 1.6), 0.5, 0.4, color=LO, alpha=0.5))
arc(ax, (2.55, 1.5), (2.55, 0.45), -0.6); arc(ax, (2.3, 0.4), (1.1, 0.55), -0.2); arc(ax, (1.0, 0.6), (1.15, 1.35), -0.4)
arc(ax, (1.4, 0.75), (1.75, 0.95), -0.5)
ax.text(1.9, 1.0, '渦の中心\n（底面近くの流れが\n集まる）', ha='center', va='center', fontsize=9)
ax.text(0.42, 0.4, '噴流と反対側の\nポート側の隅', ha='center', va='center', fontsize=9)
ax.text(0.42, 1.6, '付着側の隅', ha='center', va='center', fontsize=9)
ax.text(2.0, 1.5, '噴流が側壁に付く：\n片側だけ底面せん断が大きい', ha='center', fontsize=9, va='center')
h = [plt.Rectangle((0, 0), 1, 1, color=c, alpha=a) for c, a in ((HI, 0.55), (HI, 0.3), (AC, 0.5), (LO, 0.5))]
fig.legend(h, ['底面せん断が最大（堆積しにくい．移動・洗掘の候補）', '底面せん断が中程度（輸送される）',
               '集積の候補（仮説．粗い粒子・底面近くを動く粒子）', '底面せん断が小さい（沈降しやすい．仮説）'],
           loc='outside lower center', ncol=2, frameon=False)
fig.suptitle('流況から推察した堆砂傾向の模式図（仮説．土砂を使った実験・移動床の計算はしていない）')
fig.savefig(sys.argv[1], dpi=160)
