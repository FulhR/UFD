"""Half-car RANS (OpenFOAM simpleFoam, k-omega SST, moving road). Meshes come as closed STL files in metres, road at z=0, nose towards -x."""
import os,subprocess,shutil,re,numpy as np
H='FoamFile{version 2.0;format ascii;class %s;object %s;}\n'
def w(d,p,c,cls='dictionary'):
    f=os.path.join(d,p);os.makedirs(os.path.dirname(f),exist_ok=True);c=c if 'fvS' in p else re.sub(r'([A-Za-z0-9])\(',r'\1 (',c);c=re.sub(r'([A-Za-z0-9")])([\[{])',r'\1 \2',c);open(f,'w').write(H%(cls,p.split('/')[-1])+c)
def case(d,stls,wheels=(),U=30.,nu=1.5e-5,lev=(4,5),box=None,base=.25,np_=4,iters=450,wake=3,layers=3,road=True,x0=0.,x1=4.4,Href=1.2,yw=1.):
    """wheels: list of (stl,centre x,centre z,radius)"""
    shutil.rmtree(d,ignore_errors=True);os.makedirs(d+'/constant/triSurface')
    names=[]
    for s in list(stls)+[q[0] for q in wheels]:
        shutil.copy(s,d+'/constant/triSurface/');names.append(os.path.basename(s)[:-4])
    X=(-8,16);Y=(0,6);Z=(0,6)
    n=[round((b-a)/base) for a,b in(X,Y,Z)]
    v=' '.join('(%g %g %g)'%p for p in[(X[0],0,0),(X[1],0,0),(X[1],Y[1],0),(X[0],Y[1],0),(X[0],0,Z[1]),(X[1],0,Z[1]),(X[1],Y[1],Z[1]),(X[0],Y[1],Z[1])])
    w(d,'system/blockMeshDict',f'scale 1;vertices({v});blocks(hex(0 1 2 3 4 5 6 7)({n[0]} {n[1]} {n[2]})simpleGrading(1 1 1));edges();boundary(inlet{{type patch;faces((0 4 7 3));}}outlet{{type patch;faces((1 2 6 5));}}road{{type wall;faces((0 3 2 1));}}sym{{type symmetryPlane;faces((0 1 5 4));}}far{{type slip;faces((3 7 6 2)(4 5 6 7));}});'.replace('far{type slip','far{type patch'))
    g=''.join(f'{q}.stl{{type triSurfaceMesh;name {q};}}\n' for q in names)
    g+=f'near{{type searchableBox;min({x0-.5} 0 0);max({x1+1.} {yw+.35} {Href+.35});}} wake{{type searchableBox;min({x0-.25} 0 0);max({x1+2.6} {yw+.2} {Href+.15});}} gap{{type searchableBox;min({x0} 0 0);max({x1} {yw} .25);}}'
    rs=''.join(f'{q}{{level({lev[0]} {lev[1]});patchInfo{{type wall;}}}}\n' for q in names)
    ft=''
    for q in names: ft+=f'{{file "{q}.eMesh";level {lev[0]};}}'
    w(d,'system/surfaceFeatureExtractDict',''.join(f'{q}.stl{{extractionMethod extractFromSurface;extractFromSurfaceCoeffs{{includedAngle 140;}}writeObj no;}}\n' for q in names))
    ly=''.join(f'{q}{{nSurfaceLayers {layers};}}' for q in names)+(f'road{{nSurfaceLayers {layers};}}' if road else '')
    w(d,'system/snappyHexMeshDict',f'''castellatedMesh true;snap true;addLayers {"true" if layers else "false"};
geometry{{{g}}}
castellatedMeshControls{{maxLocalCells 4000000;maxGlobalCells 9000000;minRefinementCells 10;maxLoadUnbalance .1;nCellsBetweenLevels 3;features({ft});refinementSurfaces{{{rs}}}resolveFeatureAngle 30;
refinementRegions{{near{{mode inside;levels((1e15 2));}}wake{{mode inside;levels((1e15 {wake}));}}gap{{mode inside;levels((1e15 {wake}));}}}}locationInMesh(-6.03 3.03 3.03);allowFreeStandingZoneFaces true;}}
snapControls{{nSmoothPatch 3;tolerance 2.;nSolveIter 40;nRelaxIter 5;nFeatureSnapIter 10;implicitFeatureSnap false;explicitFeatureSnap true;multiRegionFeatureSnap false;}}
addLayersControls{{relativeSizes true;layers{{{ly}}}expansionRatio 1.25;finalLayerThickness .4;minThickness .1;nGrow 0;featureAngle 130;slipFeatureAngle 30;nRelaxIter 5;nSmoothSurfaceNormals 1;nSmoothNormals 3;nSmoothThickness 10;maxFaceThicknessRatio .5;maxThicknessToMedialRatio .3;minMedialAxisAngle 90;nBufferCellsNoExtrude 0;nLayerIter 12;nRelaxedIter 6;}}
meshQualityControls{{maxNonOrtho 65;maxBoundarySkewness 20;maxInternalSkewness 4;maxConcave 80;minVol 1e-13;minTetQuality 1e-15;minArea -1;minTwist .02;minDeterminant .001;minFaceWeight .05;minVolRatio .01;minTriangleTwist -1;nSmoothScale 4;errorReduction .75;}}mergeTolerance 1e-6;''')
    w(d,'constant/transportProperties',f'transportModel Newtonian;nu {nu};')
    w(d,'constant/turbulenceProperties','simulationType RAS;RAS{RASModel kOmegaSST;turbulence on;printCoeffs off;}')
    k=1.5*(U*.003)**2;om=k/(3*nu)
    wl='"(road|%s)"'%'|'.join(names); body='"(%s)"'%'|'.join(n_ for n_ in names)
    wb=''.join(f'{os.path.basename(q[0])[:-4]}{{type rotatingWallVelocity;origin({q[1]} 0 {q[2]});axis(0 1 0);omega {-U/q[3]};value uniform(0 0 0);}}' for q in wheels)
    mv=[n_ for n_ in names if n_ not in[os.path.basename(q[0])[:-4] for q in wheels]]
    w(d,'0/U',f'dimensions[0 1 -1 0 0 0 0];internalField uniform({U} 0 0);boundaryField{{inlet{{type fixedValue;value uniform({U} 0 0);}}outlet{{type inletOutlet;inletValue uniform(0 0 0);value uniform({U} 0 0);}}road{{type fixedValue;value uniform({U} 0 0);}}sym{{type symmetryPlane;}}"proc.*"{{type processor;}}far{{type slip;}}"({"|".join(mv)})"{{type noSlip;}}{wb}}}','volVectorField')
    w(d,'0/p',f'dimensions[0 2 -2 0 0 0 0];internalField uniform 0;boundaryField{{inlet{{type zeroGradient;}}outlet{{type fixedValue;value uniform 0;}}sym{{type symmetryPlane;}}"proc.*"{{type processor;}}far{{type slip;}}{wl}{{type zeroGradient;}}}}','volScalarField')
    for nm,dim,val,wf in(('k','0 2 -2',k,'kqRWallFunction'),('omega','0 0 -1',om,'omegaWallFunction'),('nut','0 2 -1',k/om,'nutUSpaldingWallFunction')):
        io=f'inlet{{type calculated;value uniform {val};}}outlet{{type calculated;value uniform {val};}}' if nm=='nut' else f'inlet{{type fixedValue;value uniform {val};}}outlet{{type inletOutlet;inletValue uniform {val};value uniform {val};}}'
        w(d,'0/'+nm,f'dimensions[{dim} 0 0 0 0];internalField uniform {val};boundaryField{{{io}sym{{type symmetryPlane;}}"proc.*"{{type processor;}}far{{type slip;}}{wl}{{type {wf};value uniform {val};}}}}','volScalarField')
    forces=''.join(f'f_{n_}{{type forces;libs("libforces.so");patches({n_});rho rhoInf;rhoInf 1.2;CofR(0 0 0);writeControl timeStep;writeInterval 1;log no;}}' for n_ in names)
    w(d,'system/controlDict',f'application simpleFoam;startFrom latestTime;startTime 0;stopAt endTime;endTime {iters};deltaT 1;writeControl timeStep;writeInterval 100;purgeWrite 1;writeFormat binary;writePrecision 7;timeFormat general;runTimeModifiable false;functions{{{forces}cp{{type pressure;libs("libfieldFunctionObjects.so");mode totalCoeff;rho rhoInf;rhoInf 1.2;pInf 0;UInf({U} 0 0);result ptot;writeControl none;}}surf{{type surfaces;libs("libsampling.so");writeControl writeTime;surfaceFormat vtk;formatOptions{{vtk{{format binary;legacy true;}}}}fields(p U ptot);interpolationScheme cell;surfaces{{skin{{type patch;patches({' '.join(names)});}}wake{{type cuttingPlane;planeType pointAndNormal;pointAndNormalDict{{point({x1+.35} 0 0);normal(1 0 0);}}}}low{{type cuttingPlane;planeType pointAndNormal;pointAndNormalDict{{point(0 0 .4);normal(0 0 1);}}}}mid{{type cuttingPlane;planeType pointAndNormal;pointAndNormalDict{{point(0 0.005 0);normal(0 1 0);}}}}}}}}}}')
    w(d,'system/fvSchemes','ddtSchemes{default steadyState;}gradSchemes{default cellLimited Gauss linear 1;}divSchemes{default none;div(phi,U) bounded Gauss linearUpwindV grad(U);div(phi,k) bounded Gauss upwind;div(phi,omega) bounded Gauss upwind;div((nuEff*dev2(T(grad(U))))) Gauss linear;}laplacianSchemes{default Gauss linear limited .5;}interpolationSchemes{default linear;}snGradSchemes{default limited .5;}wallDist{method meshWave;}')
    w(d,'system/fvSolution','solvers{p{solver GAMG;smoother GaussSeidel;tolerance 1e-7;relTol .05;}Phi{$p;}"(U|k|omega)"{solver smoothSolver;smoother GaussSeidel;tolerance 1e-8;relTol .1;nSweeps 1;}}SIMPLE{nNonOrthogonalCorrectors 0;consistent yes;}potentialFlow{nNonOrthogonalCorrectors 8;}relaxationFactors{equations{U .85;k .7;omega .7;}fields{p .9;}}cache{grad(U);}')
    w(d,'system/decomposeParDict',f'numberOfSubdomains {np_};method hierarchical;coeffs{{n({np_} 1 1);order xyz;}}')
    m=f'mpirun --allow-run-as-root --oversubscribe -np {np_}'
    open(d+'/run.sh','w').write(f'''true
cd "$(dirname "$0")"; source /usr/lib/openfoam/openfoam2412/etc/bashrc; export OMPI_MCA_btl_vader_single_copy_mechanism=none
blockMesh>l0;surfaceFeatureExtract>l1;mv 0 0.org;decomposePar>l2
{m} snappyHexMesh -overwrite -parallel>l3
for p in processor*;do cp -r 0.org $p/0;done
{m} potentialFoam -parallel -writephi>l5
{m} simpleFoam -parallel>l6
''')
def forces(d,name,last=100):
    import glob
    f=sorted(glob.glob(f'{d}/postProcessing/f_{name}/*/force*.dat'))[0]
    a=np.array([[float(q) for q in re.sub('[()]',' ',l).split()] for l in open(f) if l[0]!='#'])
    return a
def cda(d,names,U,last=150):
    """full-car drag area and lift area (m2) averaged over the last steps, and the spread"""
    t=0
    for n in names: a=forces(d,n);t=t+a[:,1:4]
    q=.5*1.2*U*U; D=2*t[:,0]/q;L=2*t[:,2]/q
    return D[-last:].mean(),L[-last:].mean(),D[-last:].std(),len(D)
