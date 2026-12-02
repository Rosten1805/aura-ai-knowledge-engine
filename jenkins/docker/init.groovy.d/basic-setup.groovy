// SOLO para la instancia de Jenkins desechable que usamos para probar el
// Jenkinsfile en local. Crea un admin con password conocida y desactiva el
// asistente/CSRF para poder crear y lanzar el job por API sin fricción.
// El Jenkins real (EC2, Terraform) no usa este script.

import jenkins.model.*
import hudson.security.*

def instance = Jenkins.get()

def hudsonRealm = new HudsonPrivateSecurityRealm(false)
hudsonRealm.createAccount('admin', 'admin123')
instance.setSecurityRealm(hudsonRealm)

def strategy = new FullControlOnceLoggedInAuthorizationStrategy()
strategy.setAllowAnonymousRead(false)
instance.setAuthorizationStrategy(strategy)

instance.setCrumbIssuer(null)
instance.save()
