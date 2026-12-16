(define (problem blocks-54) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b4) (clear b4) (ontable b0) (clear b1) (on b1 b0) (ontable b3) (clear b3) (ontable b2) (clear b2) (ontable b6) (clear b6) (ontable b5) (clear b5))
 (:goal (and (on b6 b2) (on b2 b4))))
