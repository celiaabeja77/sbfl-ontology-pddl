(define (problem blocks-7) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b4) (clear b1) (on b3 b4) (on b2 b3) (on b1 b2) (ontable b5) (clear b5) (ontable b0) (clear b0))
 (:goal (and (on b5 b2))))
