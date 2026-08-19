#!/usr/bin/env python3
"""Build the compact, attributed Spanish basic-vocabulary bank for 词话."""

from __future__ import annotations

import json
from pathlib import Path


SOURCE_URL = "https://github.com/doozan/spanish_data"
SOURCE_FILE = "frequency.csv"
SOURCE_REVIEWED_AT = "2026-08-18"

# The upstream frequency data determines the candidate vocabulary. 词话 keeps
# content-word lemmas that work well in short stories, then supplies concise
# Chinese learning glosses. Function words and uncommon/ambiguous forms are
# intentionally excluded from random selection.
VOCABULARY_TSV = """
ser	verbo	是；成为
estar	verbo	处于；在
tener	verbo	有；拥有
hacer	verbo	做；制作
ir	verbo	去
venir	verbo	来
ver	verbo	看见
mirar	verbo	观看；注视
decir	verbo	说；告诉
hablar	verbo	说话；交谈
escuchar	verbo	听；倾听
saber	verbo	知道；会
conocer	verbo	认识；了解
querer	verbo	想要；喜爱
poder	verbo	能够
deber	verbo	应该；欠
poner	verbo	放置
dar	verbo	给；给予
tomar	verbo	拿；喝；乘坐
llevar	verbo	携带；穿着
traer	verbo	带来
encontrar	verbo	找到；遇见
buscar	verbo	寻找
perder	verbo	丢失；输掉
ganar	verbo	赢得；赚得
vivir	verbo	生活；居住
trabajar	verbo	工作
estudiar	verbo	学习
aprender	verbo	学会
enseñar	verbo	教授；展示
leer	verbo	阅读
escribir	verbo	书写
abrir	verbo	打开
cerrar	verbo	关闭
empezar	verbo	开始
terminar	verbo	结束
quedar	verbo	留下；约定
pasar	verbo	经过；发生
volver	verbo	返回；再次
salir	verbo	出去；离开
entrar	verbo	进入
comer	verbo	吃
beber	verbo	喝
comprar	verbo	购买
pagar	verbo	付款
usar	verbo	使用
necesitar	verbo	需要
ayudar	verbo	帮助
esperar	verbo	等待；希望
recordar	verbo	记得；回想
olvidar	verbo	忘记
pensar	verbo	思考；认为
creer	verbo	相信；认为
sentir	verbo	感觉
gustar	verbo	使喜欢
amar	verbo	爱
jugar	verbo	玩；比赛
caminar	verbo	步行
correr	verbo	跑
viajar	verbo	旅行
dormir	verbo	睡觉
despertar	verbo	醒来；唤醒
cocinar	verbo	烹饪
preguntar	verbo	询问
responder	verbo	回答
cambiar	verbo	改变；更换
elegir	verbo	选择
intentar	verbo	尝试
seguir	verbo	继续；跟随
llegar	verbo	到达
llamar	verbo	打电话；称呼
conseguir	verbo	获得；设法做到
explicar	verbo	解释
mostrar	verbo	展示
mandar	verbo	发送；命令
preparar	verbo	准备
descubrir	verbo	发现
crear	verbo	创造
cuidar	verbo	照顾
romper	verbo	打破；弄坏
arreglar	verbo	修理；整理
casa	sustantivo	房子；家
hogar	sustantivo	家；家庭
familia	sustantivo	家庭；家人
madre	sustantivo	母亲
padre	sustantivo	父亲
hermano	sustantivo	兄弟
hermana	sustantivo	姐妹
hijo	sustantivo	儿子
hija	sustantivo	女儿
amigo	sustantivo	朋友
persona	sustantivo	人
niño	sustantivo	男孩；儿童
niña	sustantivo	女孩
hombre	sustantivo	男人
mujer	sustantivo	女人
nombre	sustantivo	名字
día	sustantivo	白天；一天
noche	sustantivo	夜晚
mañana	sustantivo	早晨；明天
tarde	sustantivo	下午；傍晚
tiempo	sustantivo	时间；天气
año	sustantivo	年
semana	sustantivo	星期；周
mes	sustantivo	月
hora	sustantivo	小时；时刻
mundo	sustantivo	世界
vida	sustantivo	生活；生命
trabajo	sustantivo	工作
escuela	sustantivo	学校
clase	sustantivo	课；班级
libro	sustantivo	书
palabra	sustantivo	单词；话语
historia	sustantivo	故事；历史
idioma	sustantivo	语言
pregunta	sustantivo	问题；提问
respuesta	sustantivo	回答；答案
idea	sustantivo	想法
problema	sustantivo	问题；难题
ayuda	sustantivo	帮助
camino	sustantivo	道路；路径
calle	sustantivo	街道
ciudad	sustantivo	城市
pueblo	sustantivo	村镇；人民
país	sustantivo	国家
lugar	sustantivo	地方
tienda	sustantivo	商店
mercado	sustantivo	市场
comida	sustantivo	食物；一餐
agua	sustantivo	水
café	sustantivo	咖啡；咖啡馆
pan	sustantivo	面包
fruta	sustantivo	水果
mesa	sustantivo	桌子
silla	sustantivo	椅子
puerta	sustantivo	门
ventana	sustantivo	窗户
habitación	sustantivo	房间
cocina	sustantivo	厨房；烹饪
jardín	sustantivo	花园
árbol	sustantivo	树
flor	sustantivo	花
río	sustantivo	河流
mar	sustantivo	海
montaña	sustantivo	山
playa	sustantivo	海滩
cielo	sustantivo	天空
sol	sustantivo	太阳
luna	sustantivo	月亮
estrella	sustantivo	星星
lluvia	sustantivo	雨
viento	sustantivo	风
fuego	sustantivo	火
tierra	sustantivo	土地；地球
animal	sustantivo	动物
perro	sustantivo	狗
gato	sustantivo	猫
pájaro	sustantivo	鸟
caballo	sustantivo	马
coche	sustantivo	汽车
tren	sustantivo	火车
autobús	sustantivo	公共汽车
avión	sustantivo	飞机
viaje	sustantivo	旅行
estación	sustantivo	车站；季节
mapa	sustantivo	地图
mochila	sustantivo	背包
carta	sustantivo	信；菜单
teléfono	sustantivo	电话
música	sustantivo	音乐
canción	sustantivo	歌曲
película	sustantivo	电影
foto	sustantivo	照片
color	sustantivo	颜色
dinero	sustantivo	钱
precio	sustantivo	价格
ropa	sustantivo	衣服
zapato	sustantivo	鞋
camisa	sustantivo	衬衫
fiesta	sustantivo	聚会；节日
regalo	sustantivo	礼物
cumpleaños	sustantivo	生日
salud	sustantivo	健康
médico	sustantivo	医生
hospital	sustantivo	医院
mano	sustantivo	手
cabeza	sustantivo	头
ojo	sustantivo	眼睛
corazón	sustantivo	心脏；内心
sueño	sustantivo	梦；睡意
miedo	sustantivo	害怕；恐惧
alegría	sustantivo	快乐；喜悦
amor	sustantivo	爱
recuerdo	sustantivo	回忆；纪念物
secreto	sustantivo	秘密
verdad	sustantivo	真相；事实
voz	sustantivo	声音；嗓音
sonido	sustantivo	声音
luz	sustantivo	光；灯
aire	sustantivo	空气
puente	sustantivo	桥
parque	sustantivo	公园
campo	sustantivo	田野；乡村
bosque	sustantivo	森林
isla	sustantivo	岛
barco	sustantivo	船
llave	sustantivo	钥匙
caja	sustantivo	盒子；箱子
reloj	sustantivo	钟；手表
papel	sustantivo	纸；角色
mensaje	sustantivo	消息
noticia	sustantivo	新闻；消息
plan	sustantivo	计划
viajero	sustantivo	旅行者
vecino	sustantivo	邻居
maestro	sustantivo	老师；大师
estudiante	sustantivo	学生
equipo	sustantivo	团队；设备
juego	sustantivo	游戏；比赛
pelota	sustantivo	球
bueno	adjetivo	好的
malo	adjetivo	坏的
grande	adjetivo	大的；伟大的
pequeño	adjetivo	小的
nuevo	adjetivo	新的
viejo	adjetivo	老的；旧的
joven	adjetivo	年轻的
bonito	adjetivo	漂亮的
feo	adjetivo	难看的
feliz	adjetivo	幸福的；开心的
triste	adjetivo	悲伤的
fácil	adjetivo	容易的
difícil	adjetivo	困难的
rápido	adjetivo	快速的
lento	adjetivo	缓慢的
fuerte	adjetivo	强壮的；强烈的
débil	adjetivo	虚弱的
caliente	adjetivo	热的
frío	adjetivo	冷的
claro	adjetivo	清楚的；明亮的
oscuro	adjetivo	黑暗的；深色的
limpio	adjetivo	干净的
sucio	adjetivo	脏的
abierto	adjetivo	打开的；开放的
cerrado	adjetivo	关闭的
lleno	adjetivo	满的
vacío	adjetivo	空的
cercano	adjetivo	附近的；亲近的
lejano	adjetivo	遥远的
alto	adjetivo	高的；高个的
bajo	adjetivo	低的；矮的
largo	adjetivo	长的
corto	adjetivo	短的
importante	adjetivo	重要的
posible	adjetivo	可能的
diferente	adjetivo	不同的
igual	adjetivo	相同的；平等的
amable	adjetivo	友善的
valiente	adjetivo	勇敢的
tranquilo	adjetivo	平静的
cansado	adjetivo	疲惫的
ocupado	adjetivo	忙碌的；被占用的
libre	adjetivo	自由的；空闲的
listo	adjetivo	准备好的；聪明的
seguro	adjetivo	安全的；确定的
peligroso	adjetivo	危险的
dulce	adjetivo	甜的；温柔的
salado	adjetivo	咸的
rojo	adjetivo	红色的
azul	adjetivo	蓝色的
verde	adjetivo	绿色的
blanco	adjetivo	白色的
negro	adjetivo	黑色的
primero	adjetivo	第一的
último	adjetivo	最后的
especial	adjetivo	特别的
simple	adjetivo	简单的
raro	adjetivo	奇怪的；少见的
silencioso	adjetivo	安静的
ruidoso	adjetivo	吵闹的
suave	adjetivo	柔软的；轻柔的
duro	adjetivo	坚硬的；艰难的
brillante	adjetivo	明亮的；出色的
natural	adjetivo	自然的
real	adjetivo	真实的
necesario	adjetivo	必要的
correcto	adjetivo	正确的
equivocado	adjetivo	错误的
solo	adjetivo	独自的；唯一的
junto	adjetivo	一起的；相邻的
hoy	adverbio	今天
ayer	adverbio	昨天
ahora	adverbio	现在
siempre	adverbio	总是
nunca	adverbio	从不
pronto	adverbio	很快；早
bien	adverbio	好；顺利地
mal	adverbio	不好地；错误地
aquí	adverbio	这里
allí	adverbio	那里
dentro	adverbio	里面
fuera	adverbio	外面
juntos	adverbio	一起
mucho	adverbio	很多；非常
poco	adverbio	很少；一点
todavía	adverbio	仍然；还
ya	adverbio	已经；现在
quizás	adverbio	也许
después	adverbio	之后
antes	adverbio	之前
cerca	adverbio	附近
lejos	adverbio	远处
despacio	adverbio	慢慢地
rápidamente	adverbio	迅速地
finalmente	adverbio	最终
""".strip()


def build(output: Path) -> dict[str, object]:
    words: list[dict[str, object]] = []
    seen: set[str] = set()
    for selection_rank, line in enumerate(VOCABULARY_TSV.splitlines(), start=1):
        word, part_of_speech, translation = (part.strip() for part in line.split("\t"))
        key = word.casefold()
        if key in seen:
            raise ValueError(f"重复词条：{word}")
        seen.add(key)
        words.append({
            "word": word,
            "part_of_speech": part_of_speech,
            "translation": translation,
            "selection_rank": selection_rank,
        })

    payload: dict[str, object] = {
        "exam_code": "spanish-basic",
        "language_code": "es",
        "label": "西语基础词汇",
        "source": "spanish_data / FrequencyWords",
        "source_url": SOURCE_URL,
        "source_file": SOURCE_FILE,
        "source_reviewed_at": SOURCE_REVIEWED_AT,
        "license": "CC BY-SA 3.0",
        "curation": "词话项目筛选内容词 lemma；中文学习释义由阿泽 / Codex 协作整理",
        "total": len(words),
        "words": words,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return payload


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "assets" / "vocabulary" / "spanish-basic.json"
    payload = build(output)
    print(f"wrote {payload['total']} words to {output}")


if __name__ == "__main__":
    main()
