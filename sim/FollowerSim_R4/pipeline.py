"""In-memory messages and simulation clock only. No ROS runtime or motor bridge."""
from physics import ROOT, np
import sys, os, math, types, importlib.util
from types import SimpleNamespace as NS
from unittest.mock import patch
os.environ.update(YOLO_CONFIG_DIR=str(ROOT/'settings'),YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false',YOLO_VERBOSE='false')
os.environ.pop('DISPLAY',None)
class Clock:
    def __init__(self,t): self.nanoseconds=round(t*1e9)
    def __sub__(self,o): return NS(nanoseconds=self.nanoseconds-o.nanoseconds)
class Twist:
    def __init__(self): self.linear=NS(x=0.);self.angular=NS(z=0.)
class Node:
    def __init__(self,name):pass
    def declare_parameter(self,k,v):self.config.setdefault(k,v)
    def get_parameter(self,k):return NS(value=self.config[k])
    def get_clock(self):return self
    def now(self):return Clock(self.bus.t)
    def create_timer(self,*a):pass
    def create_subscription(self,typ,topic,cb,*args):self.bus.sub.setdefault(topic,[]).append(cb)
    def create_publisher(self,typ,topic,*args):return NS(publish=lambda m:self.bus.send(topic,m))
    def get_logger(self):return self
    def info(self,*a):pass
    debug=warn=warning=error=info
class Bridge:
    def imgmsg_to_cv2(self,msg,**kwargs):return msg.frame
def load(path):
    qos=NS(QoSProfile=NS,QoSReliabilityPolicy=NS(BEST_EFFORT=0),QoSHistoryPolicy=NS(KEEP_LAST=0),QoSDurabilityPolicy=NS(VOLATILE=0),qos_profile_sensor_data=0)
    mocks={'rclpy':NS(),'rclpy.node':NS(Node=Node),'rclpy.qos':qos,'std_msgs.msg':NS(Float32MultiArray=NS,Int32MultiArray=NS),'geometry_msgs.msg':NS(Twist=Twist),'sensor_msgs.msg':NS(Image=NS,LaserScan=NS),'cv_bridge':NS(CvBridge=Bridge)}
    spec=importlib.util.spec_from_file_location('sim_'+path.split('/')[-1],ROOT/'ros2_yolo_ws/scripts'/(path+'.py'))
    mod=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,mocks):spec.loader.exec_module(mod)
    return mod
Sector=load('Lidar/lidar_sectorizer_node').LidarSectorizer
Sync=load('Image/sync_fusion_node').SyncFusionNode
Prob=load('Image/fusion_prob_node').FusionProbNode
Follow=load('MAIN/Control/follow_stop_node').FollowStopNode
class Bus:
    def __init__(self,p):
        self.t=0.;self.sub={};self.latest={};self.cmd=Twist();self.nf=0
        mount=dict(lidar_angle_offset_deg=0.,lidar_angle_sign=-1.,obstacle_stop=True)
        self.sector=self.node(Sector,dict(angle_offset_deg=0.,angle_sign=-1.))
        self.sync=self.node(Sync,mount.copy())
        self.prob=self.node(Prob,{})
        self.controller=self.node(Follow,dict(**mount,target_distance=p['gap'],linear_gain=p['gain'],
            bearing_gain=p['turn'],max_linear_speed=p['speed'],bridge_accel_mps2=p['accel'],speed_ff_gain=p['ff'],
            latency_s=p['delay'],steer_mode='bearing',target_timeout_s=.35,max_decel=p['brake']))
    def node(self,cls,cfg):
        obj=cls.__new__(cls);obj.bus=self;obj.config=cfg;obj.__init__();return obj
    def send(self,topic,msg):
        if topic=='/cmd_vel':self.cmd=msg
        elif topic=='/target_fused_prob':self.nf+=1
        self.latest[topic]=msg
        for cb in self.sub.get(topic,[]):cb(msg)
    def tick(self,i,ranges,centroids):
        self.t=i*.05
        if i%2==0:
            self.send('/scan',NS(ranges=ranges,range_min=.08,range_max=12.,angle_min=-math.pi,angle_increment=math.pi/360,angle_max=math.pi-math.pi/360))
        for arr in centroids:self.send('/target_centroid_sector',NS(data=arr))
        if i%2==0:self.sync.on_track_timer()
        if i%10==0:self.sync.gc_buffers()
        self.controller.check_stale()

class Detector:
    def __init__(self):
        import ultralytics, cv2, torch
        torch.set_num_threads(3)
        self.cv=cv2
        self.sub={};self.t=0.;self.send=self.emit
        self.model=Bus.node(self,load('ros2_yolo_live').YoloROSNode,dict(model_path=str(ROOT/'yolov8n_openvino_model')))
        self.model.model.overrides['device']='intel:cpu'
    def emit(self,topic,m):
        if topic=='/target_centroid_sector':self.centroids.append(m.data)
        if topic=='/yolo_frame':self.boxes=[m.data[j:j+5] for j in range(5,len(m.data),7)]
    def detect(self,b,t):
        image=self.cv.imdecode(np.frombuffer(b,dtype=np.uint8),self.cv.IMREAD_COLOR)
        if image is None or image.shape!=(480,640,3):raise ValueError('Expected VGA camera frame')
        self.boxes=[];self.centroids=[]
        self.model.listener_callback(NS(frame=image,header=NS(stamp=NS(sec=int(t),nanosec=round((t%1)*1e9)))))
        devices=self.model.model.predictor.model.ov_compiled_model.get_property("EXECUTION_DEVICES")
        if list(devices)!=['CPU']:raise RuntimeError('Expected OpenVINO CPU')
        return self.boxes,self.centroids

