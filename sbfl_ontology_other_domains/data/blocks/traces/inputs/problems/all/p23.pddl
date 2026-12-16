(define (problem blocks-23) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b0) (clear b3) (on b5 b0) (on b3 b5) (ontable b2) (clear b1) (on b1 b2) (ontable b4) (clear b4))
 (:goal (and (on b3 b2))))
