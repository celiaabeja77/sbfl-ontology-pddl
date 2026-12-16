(define (problem blocks-32) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b4) (clear b1) (on b1 b4) (ontable b0) (clear b3) (on b3 b0) (ontable b2) (clear b2))
 (:goal (and (on b1 b2))))
