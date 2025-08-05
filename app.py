from datetime import datetime
import requests
from flask import Flask, request, jsonify
from dbutils.pooled_db import PooledDB
import pymysql
from pymysql.cursors import DictCursor
import random
import hashlib
from flask_cors import CORS
import oss2
from ai import chat_with_deepseek
import time
# 阿里云OSS配置
OSS_ACCESS_KEY = 'LTAI5t7GbK4ioYBkLaVxkw4o'
OSS_SECRET_KEY = 'vyT8qfHyqnSr1xqA7Xyh5Bl3R1i2x4'
OSS_ENDPOINT = 'oss-cn-beijing.aliyuncs.com'  # 替换为你的Endpoint
OSS_BUCKET_NAME = 'xinnongtexian'  # 替换为你的Bucket名
# 初始化OSS客户端
auth = oss2.Auth(OSS_ACCESS_KEY, OSS_SECRET_KEY)
bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET_NAME)
class OrderNumberGenerator:
    def __init__(self):
        self.counter = 0
        self.used_numbers = set()

    def generate_order_number(self, prefix='ORD'):
        """
        生成不重复的订单号
        格式: 前缀(3字母) + 时间戳(10位) + 计数器(4位) + 随机数(4位) + 校验码(2位)
        示例: ORD1234567890001123456
        """
        while True:
            # 获取当前时间戳(秒级)
            timestamp = str(int(time.time()))[-10:]  # 取后10位

            # 计数器递增(4位)
            self.counter = (self.counter + 1) % 10000
            counter_str = f"{self.counter:04d}"

            # 随机数(4位)
            random_str = f"{random.randint(0, 9999):04d}"

            # 组合基础订单号
            base_number = f"{prefix}{timestamp}{counter_str}{random_str}"

            # 生成校验码(2位)
            checksum = hashlib.md5(base_number.encode()).hexdigest()[:2].upper()

            # 完整订单号
            order_number = f"{base_number}{checksum}"

            # 检查是否已存在
            if order_number not in self.used_numbers:
                self.used_numbers.add(order_number)
                return order_number
            # 如果重复(极小概率)，循环重新生成
generator = OrderNumberGenerator()
app = Flask(__name__)
CORS(app, supports_credentials=True)

POOL = PooledDB(
    creator=pymysql,#使用链接数据库的模块
    maxconnections=10,#连接池允许的最大连接数，0和None表示不限制连接数
    mincached=2,#初始化时，连接池中至少创建的空闲的链接，0表示不创建
    maxcached=5,#连接池中最多闲置的链接，0和None不限制
    blocking=True,#连接池中如果中没有可用连接后，是否阻塞等待，True，等待，False，不等待然后报错
    setsession=[],#开始会话前执行的命令列表，如["set datestyle to ...","set time zone ..."]
    ping=0,
    host='xinnongtexian.rwlb.rds.aliyuncs.com',
    port=3306,
    user='a52526631',
    password='101477588mdjfb!',
    database='xinnongtexian',
    charset='utf8mb4',
)
def fetch_one(sql,params):
    conn=POOL.connection()
    cursor=conn.cursor(cursor=DictCursor)
    cursor.execute(sql,params)
    result=cursor.fetchone()
    cursor.close()
    conn.close()#不是关闭连接，将此连接交还给连接池
    return result
def fetch_all(sql,params):
    conn=POOL.connection()
    cursor=conn.cursor(cursor=DictCursor)
    cursor.execute(sql,params)
    result=cursor.fetchall()
    cursor.close()
    conn.close()
    return result
def revise(sql,params):
    conn=POOL.connection()
    cursor=conn.cursor()
    cursor.execute(sql,params)
    conn.commit()
    cursor.close()
    conn.close()
    return True
def get_last_id(sql,params):
    """
       获取指定表的最大ID
       :param table_name: 表名
       :return: 最大ID
       """
    conn = POOL.connection()
    cursor = conn.cursor()

    try:
        # 直接查询最大ID，不需要插入记录
        cursor.execute(f"SELECT MAX(id) FROM xiaoxueqi.goods")
        max_id = cursor.fetchone()[0]
        return max_id if max_id is not None else 0
    except Exception as e:
        raise e
    finally:
        cursor.close()
        conn.close()
def get_last_seller_id(sql,params):
    """
       获取指定表的最大ID
       :param table_name: 表名
       :return: 最大ID
       """
    conn = POOL.connection()
    cursor = conn.cursor()

    try:
        # 直接查询最大ID，不需要插入记录
        cursor.execute(f"SELECT MAX(id) FROM seller")
        max_id = cursor.fetchone()[0]
        return max_id if max_id is not None else 0
    except Exception as e:
        raise e
    finally:
        cursor.close()
        conn.close()
def search_by_keyword(sql,params):
    conn = POOL.connection()
    cursor = conn.cursor(DictCursor)
    cursor.execute(sql, params)  # 注意参数化查询
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results
@app.route('/register',methods=['POST'])
def register():
    try:
        data = request.get_json()
        username = str(data.get('phone'))
        password = str(data.get('password'))
        password2 = password
        identity = str(data.get('identity'))

        if not username or not password or not password2:
            return jsonify({'message': '存在未填写的信息'}), 400
        if identity == 'user':
            if password == password2:
                user_dict=fetch_one("select * from user where username=%s",(username))
                if not user_dict:
                    revise("INSERT INTO xiaoxueqi.user (username, password) VALUES (%s, %s)", (username, password))
                    user=fetch_one("select * from user where username=%s",(username))
                    revise('update user set seller_id=%s where username=%s',(user['id'],username))
                    return jsonify({'message':'注册成功'}), 200
            else:
                return jsonify({'message':'两次输入密码不同'}), 400
        if identity == 'seller':
            if password == password2:
                seller_dict=fetch_one("select * from seller where username=%s",(username))
                if not seller_dict:
                    revise("INSERT INTO seller (username, password) VALUES (%s, %s)", (username, password))
                    return jsonify({'message':'注册成功'}), 200
            else:
                return jsonify({'message':'两次输入密码不同'}),400
        return jsonify({'message':'用户已存在'}), 400
    except pymysql.Error as e:
        return jsonify({'message': f'数据库错误: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'message': f'服务器错误: {str(e)}'}), 500
@app.route('/login',methods=['POST'])
def login():
    data=request.get_json()
    username = str(data.get('phone'))
    password = str(data.get('password'))
    identity = str(data.get('identity'))
    if not username or not password:
        return jsonify({'message': 'Missing required fields'}), 400
    if identity == 'user':
        user_dict=fetch_one("select * from user where username=%s and password=%s",(username,password))
        if not user_dict:
            return jsonify({'message':'用户名或密码错误'}), 400
        # session["user_info"]={"username":user_dict["username"],"id":user_dict["id"]}
    if identity == 'seller':
        seller_dict=fetch_one("select * from seller where username=%s",(username,password))
        if not seller_dict:
            return jsonify({'message':'用户名或密码错误'}), 400
        # session["seller_info"]={"username":seller_dict["username"],"id":seller_dict["id"],"score":seller_dict["score"]}
    return jsonify({'message':'success','user_id':user_dict['id']}), 200
@app.route('/demo_address',methods=['POST'])
def demo_address():
    data=request.get_json()
    user_id=str(data.get('user_id'))
    print(str(user_id))
    if not user_id:
        return jsonify({'message':'Missing required fields'}), 400
    address=fetch_all("select * from address where user_id=%s",(user_id,))
    return jsonify({'address':address}), 200
@app.route("/add_address",methods=['POST'])
def add_address():
    try:
        data = request.get_json()
        user_id = str(data.get('user_id'))
        if not user_id:
            return jsonify({'message': '未登录'}), 401
        address=str(data.get('address'))
        phone=str(data.get('phone'))
        name=str(data.get('name'))
        existing_address = fetch_one(
            "SELECT * FROM address WHERE user_id=%s AND address=%s AND phone=%s AND name=%s",
            (user_id, address, phone, name)
        )
        if existing_address:
            return jsonify({'message': '该地址,姓名，电话已存在'}), 400
        revise("INSERT INTO address (user_id, address,phone,name,isDefault) VALUES (%s, %s,%s,%s,%s)",
                   (user_id, address, phone, name, 'false'))
        return jsonify({'message': 'success'}), 200

    except pymysql.Error as e:
        return jsonify({'message': f'数据库错误: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'message': f'服务器错误: {str(e)}'}), 500
@app.route('/revise_address',methods=['POST'])
def revise_address():
    try:
        data = request.get_json()
        user_id = str(data.get('user_id'))
        if not user_id:
            return jsonify({'message': '未登录'}), 401
        address = str(data.get('address'))
        id=str(data.get('id'))
        name=str(data.get('name'))
        phone=str(data.get('phone'))
        if not address:
            return jsonify({'message': '地址不能为空'}), 400
        revise('update address set address=%s,name=%s,phone=%s where user_id=%s and id=%s',(address,name,phone,user_id,id))
        return jsonify({'message': 'success'}), 200
    except pymysql.Error as e:
        return jsonify({'message': f'数据库错误: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'message': f'服务器错误: {str(e)}'}), 500
@app.route('/revise_isdefault_address',methods=['POST'])
def revise_isdefault_address():
    data=request.get_json()
    id=str(data.get('id'))
    isDefault=str(data.get('isDefault'))
    user_id=str(data.get('user_id'))
    if isDefault:

        revise('update address set isDefault=%s where user_id=%s', ('false', user_id))
        revise('update address set isDefault=%s where id=%s',(isDefault,id))
        return jsonify({'message':'success'}), 200
    return jsonify({'message':'未进行操作'}),200
@app.route('/get_user_isdefault_address',methods=['POST'])
def get_user_isdefault_address():
    data=request.get_json()
    user_id=str(data.get('user_id'))
    address=fetch_one('select * from address where user_id=%s and isDefault=%s',(user_id,'true'))
    return jsonify({'address':address}), 200
@app.route("/delete_address",methods=['POST'])
def delete_address():
    data=request.get_json()

    id=str(data.get('id'))
    revise('delete from address where  id=%s',(id))
    return jsonify({'message': 'success'}), 200
@app.route('/demo_order',methods=['POST'])
def demo_order():
    data=request.get_json()
    user_id=str(data.get('user_id'))
    status=str(data.get('status'))
    if not user_id:
        return jsonify({'message': f'未登录'})
    if not status:
        order=fetch_all("select * from `order` where user_id=%s ",(user_id))
        revise('update `order` set revise_time=%s where user_id=%s',(datetime.now(),user_id))
        order=sorted(order, key=lambda x: str(x['revise_time'] or '0'),reverse=True)
        print(order)
        return jsonify({'message':'success','order':order,'user_id':user_id})
    else:
        order=fetch_all("select * from `order` where user_id=%s and status=%s",(user_id, status))
        revise('update `order` set revise_time=%s where user_id=%s', (datetime.now(), user_id))
        order = sorted(order, key=lambda x: str(x['revise_time'] or '0'), reverse=True)
        print(order)
        return jsonify({'message':'success','order':order,'user_id':user_id})
@app.route('/get_seller_order',methods=['POST'])
def get_seller_order():
    data=request.get_json()
    seller_id=str(data.get('seller_id'))
    order=fetch_all("select * from `order` where seller_id=%s ",(seller_id))
    return jsonify({'message':'success','order':order})

@app.route('/get_order',methods=['POST'])
def get_order():
    data=request.get_json()
    order_id=str(data.get('order_id'))
    print(order_id)
    order=fetch_one("select * from `order` where order_id=%s",(order_id))
    user=fetch_one("select * from user where id=%s",(order['user_id']))
    return jsonify({'message':'success','order':order,'user':user})

@app.route('/create_order',methods=['POST'])
def create_order():
    data=request.get_json()
    print(data,5)
    user_id=str(data.get('user_id'))
    name=str(data.get('name'))
    num=str(data.get('num'))
    volume=str(data.get('volume'))
    start_time=str(data.get('start_time'))
    end_time=str(data.get('end_time'))
    temperature=str(data.get('temperature'))
    value=str(data.get('value'))
    order_id=generator.generate_order_number()
    goods=fetch_one('select * from goods where name=%s ',(name))
    picture=goods['demo_picture']
    revise("INSERT INTO `order` (user_id, name,volume,num,start_time,end_time,temperature,order_id,value,status,picture,seller_id) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(user_id,name,volume,num,start_time,end_time,temperature,order_id,value,'unpaid',picture,goods['seller_id']))
    return jsonify({'message':'success'}), 200
@app.route('/delete_order',methods=['POST'])
def delete_order():
    data=request.get_json()
    order_id=str(data.get('order_id'))
    revise('delete from `order` where order_id=%s',(order_id))
    return jsonify({'message':'success'}), 200
@app.route('/revise_order_to_undelivered',methods=['POST'])
def revise_order_to_undelivered():
    data=request.get_json()
    order_id=str(data.get('order_id'))
    address=str(data.get('address'))
    print(order_id)
    print(address)
    revise('update `order` set status=%s, revise_time=%s,address=%s where order_id=%s',('undelivered',datetime.now(),address,order_id))
    return jsonify({'message':'success'}), 200
@app.route('/search_order',methods=['POST'])
def search_order():
    data=request.get_json()
    name=str(data.get('name'))
    user_id=str(data.get('user_id'))
    search_result = search_by_keyword("SELECT * FROM `order` WHERE name LIKE %s and user_id=%s", (f"%{name}%",user_id))
    return jsonify({'message':'success','search_result':search_result})
@app.route('/demo_goods',methods=['POST'])
def demo_goods():
    data=request.get_json()
    id=str(data.get("id"))
    goods=fetch_one("select * from goods where id=%s",(id))
    print(goods)
    seller=fetch_one("select * from seller where id=%s",(goods['seller_id']))
    return jsonify({'message':'success','goods':goods,'seller':seller})
import random
@app.route('/demo_three_goods',methods=['GET'])
def demo_three_goods():

    all_goods=fetch_all("select * from goods",())
    print(all_goods)
    m, n = 0, get_last_id('goods',None)
    print(n)
    k = 3
    result = []
    while len(result) < k:
        num = random.randint(m, n-1)
        if num not in result:  # 确保不重复
            result.append(num)
    print(result)  # 示例输出: [7, 2, 9, 4, 1]
    goods=[]
    for i in result:
        goods.append(all_goods[i])
    print(goods)
    return jsonify({'message':'success','goods':goods})
index=[]
@app.route('/random_index',methods=['GET'])
def random_index():
    global index
    index=random.sample(range(0,get_last_id('goods',None)),get_last_id('goods',None))
    print(index)
    return jsonify({'message':'success','index':index})
@app.route('/demo_all_goods', methods=['POST'])
def demo_all_goods():
    data=request.get_json()
    page=int(str(data.get('page')))
    per_page = int(str(data.get('per_page'))) # 每页5个商品
    global index
    # 计算偏移量
    offset = (page - 1) * per_page
    if not index:
        goods = fetch_all(
            "SELECT * FROM goods ORDER BY id LIMIT %s OFFSET %s",
            (per_page, offset)
        )
        return jsonify({'message':'success','goods':goods}),200
    # 按id排序并分页查询
    goods0 = fetch_all(
        "SELECT * FROM goods ",
        ()
    )
    goods=[]
    a=0
    for i in index:
        print(i)
        goods.append(goods0[i])
        a+=1
        print(goods)
        if a == per_page:
            break
    index=index[a:]
    print(goods)
    return jsonify({
        'message': 'success',
        'goods': goods,
    })
@app.route('/demo_more_goods', methods=['POST'])
def demo_more_goods():
    data=request.get_json()
    page=int(str(data.get('page')))
    per_page = int(str(data.get('per_page'))) # 每页5个商品

    # 计算偏移量
    offset = (page - 1) * per_page

    goods = fetch_all(
            "SELECT * FROM goods ORDER BY id LIMIT %s OFFSET %s",
            (per_page, offset)
        )
    print(goods)
    return jsonify({'message':'success','goods':goods}),200

@app.route('/demo_normal_goods',methods=['POST'])
def demo_normal_goods():
    data = request.get_json()
    page = int(str(data.get('page')))
    per_page = int(str(data.get('per_page')))  # 每页5个商品

    # 计算偏移量
    offset = (page - 1) * per_page

    # 按id排序并分页查询
    goods = fetch_all(
        "SELECT * FROM goods where tag=%s ORDER BY id LIMIT %s OFFSET %s",
        ('normal',per_page, offset)
    )
    print(goods)
    return jsonify({
        'message': 'success',
        'goods': goods,
    })
@app.route('/demo_cold_goods',methods=['POST'])
def demo_cold_goods():
    data = request.get_json()
    page = int(str(data.get('page')))
    per_page = int(str(data.get('per_page')))  # 每页5个商品
    # 计算偏移量
    offset = (page - 1) * per_page

    # 按id排序并分页查询
    goods = fetch_all(
        "SELECT * FROM goods where tag=%s ORDER BY id LIMIT %s OFFSET %s",
        ('cold', per_page, offset)
    )
    print(goods)
    return jsonify({
        'message': 'success',
        'goods': goods,
    })
@app.route('/demo_wedding_goods',methods=['POST'])
def demo_wedding_goods():
    data = request.get_json()
    page = int(str(data.get('page')))
    per_page = int(str(data.get('per_page'))) # 每页5个商品
    # 计算偏移量
    offset = (page - 1) * per_page

    # 按id排序并分页查询
    goods = fetch_all(
        "SELECT * FROM goods where tag=%s ORDER BY id LIMIT %s OFFSET %s",
        ('wedding', per_page, offset)
    )
    print(goods)
    return jsonify({
        'message': 'success',
        'goods': goods,
    })

@app.route('/delete_goods',methods=['POST'])
def delete_goods():
    data=request.get_json()
    id=data.get("id")
    revise('delete from goods where id=%s',(id))
    return jsonify({'message':'success'}), 200
@app.route('/add_normal_goods',methods=['POST'])
def add_normal_goods():
    data=request.get_json()
    seller_id=str(data.get('seller_id'))
    name=str(data.get('name'))
    num=str(data.get('num'))
    volume=str(data.get('volume'))
    value=str(data.get('value'))
    content_title=str(data.get('content_title'))
    content=str(data.get('content'))
    if fetch_one('select * from goods where name=%s',(name)):
        return jsonify({'message':'该商品名已被占用，请更换商品名'}),200
    revise('insert into goods (name,value,volume,num,content_title,content,seller_id,tag,temperature) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)',(name,value,volume,num,content_title,content,seller_id,'normal','常温'))
    goods=fetch_one("select * from goods where name=%s",(name))
    return jsonify({'message':'success','goods':goods}), 200
@app.route('/add_cold_goods',methods=['POST'])
def add_cold_goods():
    data=request.get_json()
    seller_id=str(data.get('seller_id'))
    name=str(data.get('name'))
    num=str(data.get('num'))
    volume=str(data.get('volume'))
    value=str(data.get('value'))
    content_title=str(data.get('content_title'))
    content=str(data.get('content'))
    temperature=str(data.get('temperature'))
    cold_time=str(data.get('cold_time'))
    if fetch_one('select * from goods where name=%s',(name)):
        return jsonify({'message':'该商品名已被占用，请更换商品名'}),200
    revise(
        'insert into goods (name,value,volume,num,content_title,content,seller_id,identity,cold_time,temperature) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (name, value, volume, num, content_title, content, seller_id, 'cold',cold_time,temperature))
    goods=fetch_one("select * from goods where name=%s",(name))
    return jsonify({'message':'success','goods':goods}), 200
@app.route('/revise_goods',methods=['POST'])
def revise_goods():
    data = request.get_json()
    id = data.get("id")
    name = str(data.get('name'))
    num = str(data.get('num'))
    volume = str(data.get('volume'))
    temperature = str(data.get('temperature'))
    value = str(data.get('value'))
    demo_picture = str(data.get('demo_picture'))
    content_title = str(data.get('content_title'))
    content = str(data.get('content'))
    revise('''update goods set 
              name=%s,
              value=%s,
              volume=%s,
              temperature=%s,
              num=%s,
              demo_picture=%s,
              content_title=%s,
              content=%s 
              where id=%s''',
           (name, value, volume, temperature, num, demo_picture, content_title, content, id))
    return jsonify({'message':'success'}), 200
@app.route('/search_goods',methods=['POST'])
def search_goods():
    data=request.get_json()
    keyword = str(data.get('keyword'))
    user_id=str(data.get('user_id'))
    revise('insert into search_history (user_id,keyword)values (%s,%s)',(user_id,keyword))
    if not keyword:
        return jsonify({'message':'Missing required fields'}), 400
    search_result=search_by_keyword("SELECT * FROM goods WHERE name LIKE %s",(f"%{keyword}%",))
    if search_result:
        print(search_result)
        return jsonify({'message': 'success', 'goods': search_result})
    return jsonify({'message': 'not found'}), 404
@app.route('/demo_search_history',methods=['POST'])
def demo_search_history():
    data=request.get_json()
    user_id=str(data.get("user_id"))
    search_history=fetch_all("select * from search_history where user_id=%s",(user_id))
    return jsonify({'message':'success','search_history':search_history}),200
@app.route('/delete_search_history',methods=['POST'])
def delete_search_history():
    data=request.get_json()
    keyword=str(data.get("keyword"))
    revise('delete from search_history where keyword=%s',(keyword))
    return jsonify({'message':'success'}), 200
@app.route("/delete_all_search_history",methods=['POST'])
def delete_all_search_history():
    data=request.get_json()
    user_id=str(data.get("user_id"))
    revise('delete from search_history where user_id=%s',(user_id))
    return jsonify({'message':'success'}), 200
@app.route('/recommended_search',methods=['GET'])
def recommended_search():
    recommended_search=fetch_all("select * from recommended_search",())
    return jsonify({'message':'sucess','recommended_search':recommended_search}),200
@app.route('/upload_image', methods=['POST'])
def upload_image():
    if 'image' not in request.files:
        return jsonify({'error': '未上传图片'}), 400

    file = request.files['image']
    if file.filename == '':
        return jsonify({'error': '空文件'}), 400
    user_id=request.form.get('user_id', 0)
    goods_id=request.form.get('goods_id',0)
    seller_id=request.form.get('seller_id',0)
    print(user_id)
    if user_id:
    # 生成唯一文件名（防止覆盖）
        filename = f"images/users/{user_id}.jpeg"

        try:
            # 上传到OSS
            bucket.put_object(filename, file)

            # 生成访问URL（可以是公有URL或私有签名URL）
            image_url = f"https://{OSS_BUCKET_NAME}.{OSS_ENDPOINT}/{filename}"
            print(image_url)
            revise('update user set picture=%s where id=%s',(image_url,user_id))
            revise('update seller set picture=%s where id=%s', (image_url, user_id))
            return jsonify({'url': image_url})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    if goods_id:
        # 生成唯一文件名（防止覆盖）
        filename = f"images/goods/{goods_id}.jpeg"

        try:
            # 上传到OSS
            bucket.put_object(filename, file)

            # 生成访问URL（可以是公有URL或私有签名URL）
            image_url = f"https://{OSS_BUCKET_NAME}.{OSS_ENDPOINT}/{filename}"
            print(image_url)
            revise('update goods set demo_picture=%s where id=%s', (image_url, goods_id))
            return jsonify({'url': image_url})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    if seller_id:
        # 生成唯一文件名（防止覆盖）
        filename = f"images/sellers/{seller_id}.jpeg"

        try:
            # 上传到OSS
            bucket.put_object(filename, file)

            # 生成访问URL（可以是公有URL或私有签名URL）
            image_url = f"https://{OSS_BUCKET_NAME}.{OSS_ENDPOINT}/{filename}"
            print(image_url)
            revise('update seller set picture=%s where id=%s', (image_url, seller_id))
            return jsonify({'url': image_url})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

@app.route('/show_image',methods=['POST'])
def show_image():
    # 从OSS获取图片
    data=request.get_json()
    user_id = data['user_id']
    goods_id = data['goods_id']
    seller_id = data['seller_id']
    print(user_id)
    if user_id:
        user=fetch_one('select * from user where id=%s',(user_id,))
        return jsonify({'message': 'success','url':user['picture']})
    if goods_id:
        goods=fetch_one('select * from goods where id=%s',(goods_id,))
        return jsonify({'message':'success','url':goods['demo_picture']})
    if seller_id:
        seller=fetch_one('select * from seller where id=%s',(seller_id,))
        return jsonify({'message':'success','url':seller['picture']})

@app.route('/revise_user_name',methods=['POST'])
def revise_user_name():
    data=request.get_json()
    user_id=data['user_id']
    name=str(data['name'])
    print(name)
    revise('update user set name=%s where id=%s',(name,user_id))
    return jsonify({'message':'success'}), 200
@app.route('/get_user_information',methods=['POST'])
def get_user_information():
    data=request.get_json()
    user_id=data['user_id']
    user=fetch_one('select * from user where id=%s',(user_id,))
    return jsonify({'message':'success','user':user}), 200
@app.route('/revise_password',methods=['POST'])
def revise_password():
    data=request.get_json()
    user_id=data['user_id']
    password=str(data['password'])
    revise('update user set password=%s where id=%s',(password,user_id))
    return jsonify({'message':'success'}), 200
@app.route('/get_password',methods=['POST'])
def get_password():
    data=request.get_json()
    user_id=data['user_id']
    user=fetch_one('select * from user where id=%s',(user_id,))
    password=user['password']
    return jsonify({'message':'success','password':password}), 200
@app.route('/chat_ai',methods=['POST'])
def chat_ai():
    data=request.get_json()
    user_id=data['user_id']
    message=data['message']
    response=chat_with_deepseek(message)
    date=time.strftime("%Y-%m-%d")
    Time=time.strftime("%H:%M:%S")
    revise('insert into ai (user_id,direction,content,date,time) values (%s,%s,%s,%s,%s)',(user_id,'right',message,date,Time))
    revise('insert into ai (user_id,direction,content,date,time) values (%s,%s,%s,%s,%s)',(user_id,'left',response,date,None))
    return jsonify({'message':'success','response':response}), 200
@app.route('/get_ai_chat',methods=['POST'])
def get_ai_chat():
    data=request.get_json()
    user_id=data['user_id']
    chat=fetch_all('select * from ai where user_id=%s',(user_id,))
    return jsonify({'message':'success','chat':chat}), 200
@app.route('/get_seller_goods',methods=['POST'])
def get_seller_goods():
    data=request.get_json()
    seller_id=data['seller_id']
    goods=fetch_all('select * from goods where seller_id=%s',(seller_id,))
    seller=fetch_one('select * from seller where id=%s',(seller_id,))
    goods_fans=fetch_all('select * from user_focus where seller_id=%s',(seller_id,))
    goods_fans=len(goods_fans)
    return jsonify({'message':'success','goods':goods,'seller':seller,'goods_fans':goods_fans}), 200
@app.route('/get_seller_value_goods',methods=['POST'])
def get_seller_value_goods():
    data=request.get_json()
    seller_id=data['seller_id']
    goods=fetch_all('select * from goods where seller_id=%s',(seller_id,))
    print(goods)
    goods = sorted(goods, key=lambda x: float(x['value'] or 0))
    print(goods)
    return jsonify({'message':'success','goods':goods})
@app.route('/get_seller_sales_goods',methods=['POST'])
def get_seller_sales_goods():
    data=request.get_json()
    seller_id=data['seller_id']
    goods=fetch_all('select * from goods where seller_id=%s',(seller_id,))
    print(goods)
    goods = sorted(goods, key=lambda x: float(x['sales'] or 0))
    print(goods)
    return jsonify({'message':'success','goods':goods})
@app.route('/add_user_prefer',methods=['POST'])
def add_user_prefer():
    data=request.get_json()
    user_id=data['user_id']
    goods_id=data['goods_id']
    revise('insert into user_prefer (user_id,goods_id) values (%s,%s)',(user_id,goods_id))
    return jsonify({'message':'success'}), 200
@app.route('/delete_user_prefer',methods=['POST'])
def delete_user_prefer():
    data=request.get_json()
    user_id=data['user_id']
    goods_id=data['goods_id']
    revise('delete from user_prefer where user_id=%s and goods_id=%s',(user_id,goods_id))
    return jsonify({'message':'success'}), 200
@app.route('/get_one_user_prefer',methods=['POST'])
def get_one_user_prefer():
    data=request.get_json()
    user_id=data['user_id']
    goods_id=data['goods_id']
    if fetch_one('select * from user_prefer where user_id=%s and goods_id=%s',(user_id,goods_id)):
        return jsonify({'message':'success','status':'true'}), 200
    return jsonify({'message':'success','status':'false'}), 200
@app.route('/get_user_prefer',methods=['POST'])
def get_user_prefer():
    data=request.get_json()
    user_id=data['user_id']
    user_prefer=fetch_all('select * from user_prefer where user_id=%s',(user_id,))
    goods=[]
    for i in user_prefer:
        goods.append(fetch_one('select * from goods where id=%s',(i['goods_id'],)))
    return jsonify({'message':'success','goods':goods}),200
@app.route('/add_user_focus',methods=['POST'])
def add_user_focus():
    data=request.get_json()
    user_id=data['user_id']
    seller_id=data['seller_id']
    revise('insert into user_focus (user_id,seller_id) values (%s,%s)',(user_id,seller_id))
    fans=fetch_one('select fans from seller where id=%s',(seller_id,))
    print(fans)
    revise('update seller set fans=%s where id=%s',(fans['fans']+1,seller_id))
    return jsonify({'message':'success'}),200
@app.route('/delete_user_focus',methods=['POST'])
def delete_user_focus():
    data=request.get_json()
    user_id=data['user_id']
    seller_id=data['seller_id']
    revise('delete from user_focus where user_id=%s and seller_id=%s',(user_id,seller_id))
    fans = fetch_one('select fans from seller where id=%s', (seller_id,))

    revise('update seller set fans=%s where id=%s', (fans['fans'] - 1, seller_id))
    return jsonify({'message':'success'}),200
@app.route('/get_user_focus',methods=['POST'])
def get_user_focus():
    data=request.get_json()
    user_id=data['user_id']
    seller=[]
    user_focus=fetch_all('select * from user_focus where user_id=%s',(user_id,))
    for i in user_focus:
        seller.append(fetch_one('select * from seller where id=%s',i['seller_id']))
    return jsonify({'message':'success','seller':seller})
@app.route('/get_one_user_focus',methods=['POST'])
def get_one_user_focus():
    data=request.get_json()
    user_id=data['user_id']
    seller_id=data['seller_id']
    if fetch_one('select * from user_focus where user_id=%s and seller_id=%s',(user_id,seller_id)):
        return jsonify({'message':'success','status':'true'}), 200
    return jsonify({'message':'success','status':'false'}), 200
@app.route('/get_seller_information',methods=['GET'])
def get_seller_information():
    all_sellers=fetch_all("select * from seller",())
    print(all_sellers)
    m, n = 0, get_last_seller_id('seller',None)
    print(n)
    k = 4
    result = []
    while len(result) < k:
        num = random.randint(m, n-1)
        if num not in result:  # 确保不重复
            result.append(num)
    print(result)  # 示例输出: [7, 2, 9, 4, 1]
    sellers=[]
    for i in result:
        sellers.append(all_sellers[i])
    print(sellers)
    return jsonify({'message':'success','sellers':sellers})

if __name__ == '__main__':
    app.run(host='0.0.0.0',port=5000,debug=True)