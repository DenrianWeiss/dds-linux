"""RG DDS first SD boot. Validate the running root before any storage operation."""
from collections import deque
import math
import json,os,pwd,grp,re,subprocess,sys,shutil,time
from pathlib import Path
GiB=1<<30
state=Path('/var/lib/dds-setup')
pending=state/'pending'
runtime=Path('/run/dds-setup')
card=Path('/media/dds-card')
def run(*args,data=None):
    return subprocess.run(args,input=data,capture_output=True,text=True,check=True).stdout.strip()
def require(ok,text):
    if not ok:raise ValueError(text)
def vm():
    return b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes()
def sd(path):
    if vm() and path in ('/dev/vda','/dev/vda1'):return '/dev/vda'
    m=re.fullmatch(r'/dev/(mmcblk[0-9]+)p[0-9]+',path)
    require(m and Path('/sys/block',m[1],'device/type').read_text().strip()=='SD','仅支持 SD 卡')
    return '/dev/'+m[1]
def size(dev):return int(run('blockdev','--getsize64',dev))
def table(disk):
    return json.loads(run('sfdisk','--json',disk))['partitiontable']
def partition(t,dev,uid):
    parts=t['partitions']
    require(t['label']=='gpt' and t['sectorsize']==512 and len(parts)==1,'仅支持单分区 GPT')
    p=parts[0]
    require(p['node']==dev and p['start']==2048 and p['name']=='DDS_ROOT' and
            p['uuid'].lower()==uid.lower() and p['type'].lower()=='0fc63daf-8483-4772-8e79-3d69d8477de4','分区标识不匹配')
    return p
def detect():
    dev=run('findmnt','-nro','SOURCE','/')
    require(run('findmnt','-nro','FSTYPE','/')=='ext4' and run('blkid','-s','LABEL','-o','value',dev)=='DDS_ROOT','不是 DDS 根文件系统')
    current=size(dev)
    if re.fullmatch(r'/dev/loop[0-9]+',dev):
        file=Path('/sys/block',Path(dev).name,'loop/backing_file').read_text().strip()
        require(file in (str(card/'dds-kde.ext4'),str(card/'dds-root.ext4')),'不是 SD 系统文件')
        require(run('findmnt','-nro','FSTYPE','-M',card)=='exfat','外层文件系统不是 exFAT')
        sd(run('findmnt','-nro','SOURCE','-M',card))
        require(run('losetup','-n','-O','OFFSET,SIZELIMIT',dev).split()==['0','0'],'不支持偏移镜像')
        current=Path(file).stat().st_size
        maximum=max(current,min(512*GiB,current+shutil.disk_usage(card).free-GiB))
        return dict(dev=dev,kind='file',target=file,current=current,maximum=maximum)
    disk=sd(dev)
    uid=(state/'partuuid').read_text().strip()
    p=partition(table(disk),dev,uid)
    current=p['size']*512
    maximum=(size(disk)//(1<<20)-2)*(1<<20)
    require(maximum>=current,'容量异常')
    return dict(dev=dev,kind='disk',target=disk,current=current,maximum=maximum,uid=uid)
CHUNK=32<<20
def extend_image(f,start,goal,report,clock=time.monotonic):
    # Drop the exFAT inode lock between bounded extensions of the live loop file.
    fd=f.fileno()
    pos=start
    require(goal>start and os.fstat(fd).st_size==start,'系统文件大小已变化')
    samples=deque([(clock(),start)])
    report(progress='正在扩展系统文件',done=0,total=goal-start,rate=None,eta=None)
    while pos<goal:
        end=min(goal,pos+CHUNK)
        require(os.fstat(fd).st_size==pos,'系统文件大小已变化，扩容已暂停')
        require(shutil.disk_usage(card).free>=GiB+end-pos,'SD 卡剩余空间不足，已保留已写入的部分')
        os.ftruncate(fd,end)
        os.fsync(fd)
        require(os.fstat(fd).st_size==end,'系统文件大小校验失败')
        pos=end
        now=clock()
        while len(samples)>1 and now-samples[1][0]>=8:
            samples.popleft()
        elapsed=now-samples[0][0]
        rate=(pos-samples[0][1])/elapsed if elapsed>0 else None
        samples.append((now,pos))
        report(progress='正在扩展系统文件',done=pos-start,total=goal-start,rate=rate,
               eta=math.ceil((goal-pos)/rate) if rate else None)

def grow(info,goal,report=lambda **msg:None):
    dev=info['dev']
    target=info['target']
    require(info==detect() and info['current']<=goal<=info['maximum'],'存储状态变化，请重新检查容量')
    if info['kind']=='file':
        if goal>info['current']:
            with open(target,'r+b',buffering=0) as f:
                extend_image(f,info['current'],goal,report)
        report(progress='正在刷新系统设备容量')
        run('losetup','-c',dev)
    elif goal>info['current']:
        report(progress='正在扩展 SD 卡分区')
        backup=state/'partition-table.before'
        if not backup.exists():
            backup.write_text(run('sfdisk','--dump',target)+'\n')
            os.sync()
        # -N edits only the existing entry. Keep its start, UUID, name and type.
        run('sfdisk','--no-reread','--no-tell-kernel','--wipe','never','--wipe-partitions','never',
            '-N','1',target,data='size='+str(goal//512)+'\n')
        os.sync()
        p=partition(table(target),dev,info['uid'])
        require(p['size']*512==goal,'分区容量校验失败')
        try:run('partx','--update','--nr','1',target)
        except subprocess.CalledProcessError:pass
    if size(dev)!=goal:
        require(info['kind']=='disk','系统文件扩容未生效')
        return False
    report(progress='正在扩展并校验 ext4 文件系统')
    run('resize2fs',dev)
    v=os.statvfs('/')
    require(v.f_blocks*v.f_frsize>goal*.88,'文件系统容量校验失败')
    return True

def validate(login,secret):
    current=pwd.getpwuid(1000).pw_name
    require(re.fullmatch('[a-z][a-z0-9_-]{0,30}',login),'用户名须以小写字母开头，只能包含小写字母、数字、短横线和下划线')
    if login!=current:
        require(subprocess.run(['pgrep','-u','1000'],stdout=subprocess.DEVNULL).returncode==1,'请先退出 USB 或其他终端的登录，再修改用户名')
        require(not Path('/home',login).exists(),'用户目录已存在')
        for lookup in (pwd.getpwnam,grp.getgrnam):
            try:lookup(login)
            except KeyError:continue
            raise ValueError('该名称已被系统使用')
    if login!=current or secret:
        require(6<=len(secret)<=96 and all(32<=ord(x)<127 and x!=':' for x in secret),'密码需 6 至 96 个英文字符，不能含冒号')
    return current

def configure(login,secret):
    current=validate(login,secret)
    run('/usr/local/lib/dds/account.sh','/',login,current)
    if secret:run('chpasswd',data=login+':'+secret+'\n')
    require('sudo' in run('id','-nG',login).split(),'sudo 组校验失败')
    require(pwd.getpwuid(1000).pw_name==login,'账号校验失败')
    for f in ['shadow-','gshadow-']:(Path('/etc')/f).unlink(missing_ok=True)
def mark():
    os.sync()
    (state/'complete').touch()
    pending.unlink(missing_ok=True)
    os.sync()
def client():
    info=detect()
    ui=subprocess.Popen(['setpriv','--reuid=lightdm','--regid=lightdm','--init-groups','--no-new-privs',
        '/usr/bin/python3','-B','/usr/local/lib/dds/wizard.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        text=True,env=dict(os.environ,HOME='/var/lib/lightdm',LANG='zh_CN.UTF-8',LC_ALL='zh_CN.UTF-8',GTK_IM_MODULE='simple',GDK_BACKEND='x11'))
    def tell(**msg):
        ui.stdin.write(json.dumps(msg)+'\n')
        ui.stdin.flush()
    tell(info=info,login=pwd.getpwuid(1000).pw_name)
    for line in ui.stdout:
        try:
            req=json.loads(line)
            login=req['login']
            secret=req['password']
            validate(login,secret)
            target=int(req['bytes'])
            require(target in (info['current'],info['maximum']) or target%GiB==0,'容量无效')
            tell(progress='正在调整系统容量，请保持供电')
            online=grow(info,target,tell)
            tell(progress='正在设置账号')
            configure(login,secret)
            if online:mark()
            else:
                (state/'finish-grow').write_text(str(target))
                pending.touch()
                os.sync()
            (runtime/'reboot').touch()
            tell(progress='设置完成，即将重启。下次请选择 SD Boot')
            time.sleep(3)
            break
        except (ValueError,KeyError,TypeError,subprocess.SubprocessError,OSError) as exc:
            print('DDS setup failure:',type(exc).__name__,getattr(exc,'cmd',['unknown'])[0],flush=True)
            info=detect()
            error=str(exc) if isinstance(exc,ValueError) else '操作未完成，请检查存储空间和账号后重试'
            if isinstance(exc,OSError) and exc.errno==28:error='SD 卡空间不足，请检查当前容量'
            tell(info=info,login=pwd.getpwuid(1000).pw_name,error=error)
    ui.terminate()
    ui.wait()
if __name__=='__main__':
    if sys.argv[1]=='probe':
        try:
            info=detect()
            if (state/'finish-grow').exists():
                if grow(info,int((state/'finish-grow').read_text())):
                    mark()
                    (state/'finish-grow').unlink()
                sys.exit(1)
        except Exception as exc:
            print('DDS setup:',exc)
            sys.exit(1)
    elif sys.argv[1]=='client':client()
