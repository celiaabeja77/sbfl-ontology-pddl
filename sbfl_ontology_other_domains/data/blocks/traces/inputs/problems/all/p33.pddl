(define (problem blocks-33) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b0) (clear b0) (ontable b3) (clear b3) (ontable b1) (clear b4) (on b4 b1) (ontable b2) (clear b2))
 (:goal (and (on b4 b1) (on b2 b3) (on b0 b4))))
