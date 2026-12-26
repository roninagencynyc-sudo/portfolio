import argparse
from pathlib import Path
from tutor_agent.dashboard import DashboardService, serve

def main():
    parser=argparse.ArgumentParser(description='Run the synthetic local tutor dashboard')
    parser.add_argument('--port',type=int,default=8080); parser.add_argument('--data-dir',default='.local-data'); args=parser.parse_args()
    service=DashboardService(Path(args.data_dir)); service.seed_employee('demo-alex',team='demo',metrics={'lessons_completed':2,'quiz_scores':[80],'time_spent':30,'skills_by_level':{'Workflow basics':1},'stuck_points':['verification'],'engagement_trends':[1,2]})
    print(f'Synthetic demo: http://127.0.0.1:{args.port}',flush=True); serve(service,args.port)
if __name__=='__main__': main()
