(define (problem blocks-8) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b4) (clear b4) (ontable b5) (clear b5) (ontable b0) (clear b2) (on b2 b0) (ontable b1) (clear b1) (ontable b3) (clear b3))
 (:goal (and (on b1 b0) (on b0 b4))))
