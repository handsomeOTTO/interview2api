param(
    [string]$SdkPath
)

$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path

if ([string]::IsNullOrWhiteSpace($SdkPath)) {
    if (-not [string]::IsNullOrWhiteSpace($env:ANDROID_HOME)) {
        $SdkPath = $env:ANDROID_HOME
    } elseif (-not [string]::IsNullOrWhiteSpace($env:ANDROID_SDK_ROOT)) {
        $SdkPath = $env:ANDROID_SDK_ROOT
    } else {
        throw 'Pass -SdkPath or set ANDROID_HOME (ANDROID_SDK_ROOT is also supported).'
    }
}
$SdkPath = (Resolve-Path -LiteralPath $SdkPath).Path

$buildTools = Join-Path $SdkPath 'build-tools\35.0.1'
$platformDir = Join-Path $SdkPath 'platforms\android-34'
$androidJar = Join-Path $platformDir 'android.jar'
$aapt2 = Join-Path $buildTools 'aapt2.exe'
$d8 = Join-Path $buildTools 'd8.bat'
$zipalign = Join-Path $buildTools 'zipalign.exe'
$apksigner = Join-Path $buildTools 'apksigner.bat'
foreach ($required in @($androidJar, $aapt2, $d8, $zipalign, $apksigner)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Android SDK tool not found: $required"
    }
}

$javacCommand = Get-Command javac -ErrorAction SilentlyContinue
$keytoolCommand = Get-Command keytool -ErrorAction SilentlyContinue
if ($env:JAVA_HOME) {
    $javacPath = Join-Path $env:JAVA_HOME 'bin\javac.exe'
    $keytoolPath = Join-Path $env:JAVA_HOME 'bin\keytool.exe'
} else {
    if (-not $javacCommand -or -not $keytoolCommand) {
        throw 'Set JAVA_HOME or put javac and keytool on PATH.'
    }
    $javacPath = $javacCommand.Source
    $keytoolPath = $keytoolCommand.Source
}
foreach ($required in @($javacPath, $keytoolPath)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Java tool not found: $required"
    }
}

$buildDir = Join-Path $projectDir 'build'
$generatedDir = Join-Path $buildDir 'generated'
$classesDir = Join-Path $buildDir 'classes'
$dexDir = Join-Path $buildDir 'dex'
New-Item -ItemType Directory -Force -Path $generatedDir, $classesDir, $dexDir | Out-Null
$resourceZip = Join-Path $buildDir 'compiled-resources.zip'
$resourceApk = Join-Path $buildDir 'resources.ap_'
$unsignedApk = Join-Path $buildDir 'unsigned.apk'
$alignedApk = Join-Path $buildDir 'aligned.apk'
$debugKey = Join-Path $buildDir 'debug.keystore'
$apk = Join-Path $buildDir 'interview2api-demo-debug.apk'
$classesDex = Join-Path $dexDir 'classes.dex'
foreach ($output in @($resourceZip, $resourceApk, $unsignedApk, $alignedApk, $apk, $classesDex)) {
    if (Test-Path -LiteralPath $output -PathType Leaf) {
        Remove-Item -LiteralPath $output -Force
    }
}

& $aapt2 compile -o $resourceZip (Join-Path $projectDir 'src\main\res\values\ids.xml')
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed with exit code $LASTEXITCODE" }
& $aapt2 link --manifest (Join-Path $projectDir 'src\main\AndroidManifest.xml') `
    -I $androidJar --java $generatedDir --min-sdk-version 23 --target-sdk-version 34 `
    --version-code 1 --version-name 1.0 -o $resourceApk $resourceZip
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed with exit code $LASTEXITCODE" }

$javaSources = @(
    (Join-Path $generatedDir 'dev\interview2api\demo\R.java'),
    (Join-Path $projectDir 'src\main\java\dev\interview2api\demo\MainActivity.java')
)
& $javacPath -encoding UTF-8 -source 8 -target 8 -bootclasspath $androidJar -d $classesDir $javaSources
if ($LASTEXITCODE -ne 0) { throw "javac failed with exit code $LASTEXITCODE" }

$classFiles = @(Get-ChildItem -LiteralPath $classesDir -Filter '*.class' -File -Recurse |
    Select-Object -ExpandProperty FullName)
& $d8 --lib $androidJar --min-api 23 --output $dexDir $classFiles
if ($LASTEXITCODE -ne 0) { throw "d8 failed with exit code $LASTEXITCODE" }

Copy-Item -LiteralPath $resourceApk -Destination $unsignedApk -Force
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($unsignedApk, [System.IO.Compression.ZipArchiveMode]::Update)
try {
    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
        $archive,
        (Join-Path $dexDir 'classes.dex'),
        'classes.dex',
        [System.IO.Compression.CompressionLevel]::Optimal
    ) | Out-Null
} finally {
    $archive.Dispose()
}

& $zipalign -f -p 4 $unsignedApk $alignedApk
if ($LASTEXITCODE -ne 0) { throw "zipalign failed with exit code $LASTEXITCODE" }

if (-not (Test-Path -LiteralPath $debugKey -PathType Leaf)) {
    & $keytoolPath -genkeypair -keystore $debugKey -storepass android -keypass android `
        -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 `
        -dname 'CN=Android Debug,O=Android,C=US' -noprompt
    if ($LASTEXITCODE -ne 0) { throw "keytool failed with exit code $LASTEXITCODE" }
}

& $apksigner sign --ks $debugKey --ks-pass pass:android --key-pass pass:android --out $apk $alignedApk
if ($LASTEXITCODE -ne 0) { throw "apksigner sign failed with exit code $LASTEXITCODE" }
& $apksigner verify --verbose $apk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed with exit code $LASTEXITCODE" }

Write-Output "Built $apk"
