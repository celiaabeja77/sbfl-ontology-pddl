(define (problem blocks-25) (:domain blocks)
 (:objects b0 b1 b2 b3)
 (:init (handempty) (ontable b2) (clear b2) (ontable b1) (clear b1) (ontable b0) (clear b0) (ontable b3) (clear b3))
 (:goal (and (on b1 b3))))
