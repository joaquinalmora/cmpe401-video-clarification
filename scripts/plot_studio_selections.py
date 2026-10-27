"""Plot recorded control selections without targets or model execution."""
import argparse
import json
from pathlib import Path


ROOT=Path(__file__).resolve().parents[1]


def artifact(value):
    if 'Confidential' in value.parts:raise ValueError('Confidential path forbidden')
    path=value.resolve()
    if 'Confidential' in path.parts or not any(path.is_relative_to(ROOT/folder) for folder in ['reports','outputs']):raise ValueError('Project report/output artifacts only')
    return path


def plot(source,output):
    source=artifact(source);output=artifact(output)
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MultipleLocator
    if output.exists():raise ValueError('Fresh figure output required')
    result=json.loads(source.read_text())
    labels=['Original','Filter','Conditional','Always search']
    keys=['original','filter','recover_if_empty','always_search']
    colors=['#69737c','#177e78','#177e78','#385ebd']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False})
    fig,ax=plt.subplots(figsize=(10.4,4.2))
    fig.subplots_adjust(left=.145,right=.97,top=.83,bottom=.23)
    fig.patch.set_facecolor('#faf9f5');ax.set_facecolor('#faf9f5')
    region=result.get('actual_shared_crop_region')
    if region is not None:ax.axvspan(*region,color='#385ebd',alpha=.07)
    for y,(key,color) in enumerate(zip(keys,colors)):
        selected=result['policies'][key]['selected']
        if selected is None:
            ax.text(2,y,'Unresolved',va='center',color=color);continue
        left,right=selected['start'],selected['end']
        ax.barh(y,right-left,left=left,height=.34,color=color,zorder=3)
        ax.text(left-2,y,f'{left:.1f}',ha='right',va='center',fontsize=9,color='#41464b')
        ax.text(right+1.8,y,f'{right:.1f}',ha='left',va='center',fontsize=9,color='#41464b')
    duration=result['workers'][0]['resources']['actual_source_duration']
    ax.set_yticks(range(4),labels);ax.tick_params(axis='y',length=0,pad=12);ax.invert_yaxis()
    ax.set_xlim(0,duration+10);ax.set_xticks(range(0,int(duration)+1,30));ax.xaxis.set_minor_locator(MultipleLocator(10))
    ax.grid(axis='x',alpha=.17,zorder=0);ax.set_xlabel(f'Seconds within the fixed {duration:g}-second clip',labelpad=9)
    ax.set_title(f'One scripted “{result["scripted_reply"]}” reply; four recorded selections',loc='left',fontweight='bold',pad=18)
    support=f'crop [{region[0]:g}, {region[1]:g}] shaded' if region is not None else 'no crop executed'
    fig.text(.03,.035,f'Reused TRAIN illustration • {support} • no target annotation or accuracy assessment',fontsize=9,color='#525a61')
    fig.savefig(output,dpi=180);plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();plot(args.input,args.output)
