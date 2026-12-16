(define (problem blocks-38) (:domain blocks)
 (:objects b0 b1 b2 b3 b4)
 (:init (handempty) (ontable b2) (clear b0) (on b0 b2) (ontable b3) (clear b3) (ontable b4) (clear b4) (ontable b1) (clear b1))
 (:goal (and (on b0 b3) (on b3 b1) (on b2 b4))))
