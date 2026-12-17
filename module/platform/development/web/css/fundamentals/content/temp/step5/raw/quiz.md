1. Một trang có nhiều đoạn p lồng trong .card, nhưng nhóm chỉ muốn chọn p là con trực tiếp thay vì mọi hậu duệ. Bộ chọn nào phù hợp?
A. Dùng .card p để chọn p tại mọi cấp hậu duệ bên trong.
B. Dùng .card + p để chọn p là anh em đứng ngay sau.
C. Dùng .card ~ p để chọn p là anh em đứng phía sau.
D. Dùng .card > p để chọn p ở đúng cấp con trực tiếp.
Đáp án đúng: D

2. Một thuộc tính data-kind có thể là Alert hoặc alert, và bộ chọn cần khớp không phân biệt chữ hoa chữ thường. Cách nào đúng?
A. Dùng [data-kind="alert" s] để so khớp không phân biệt.
B. Dùng [data-kind="alert" i] để so khớp không phân biệt.
C. Dùng [data-kind~="alert"] để bỏ qua chữ hoa chữ thường.
D. Dùng [data-kind|="alert"] để bỏ qua chữ hoa chữ thường.
Đáp án đúng: B

3. Một thẻ .panel cần đổi đường viền khi có phần tử img là con trực tiếp, không sửa class bằng JavaScript. Bộ chọn nào phù hợp?
A. Dùng .panel:is(> img) để kiểm tra quan hệ con trực tiếp.
B. Dùng .panel:not(> img) để kiểm tra quan hệ con trực tiếp.
C. Dùng .panel:has(> img) để kiểm tra quan hệ con trực tiếp.
D. Dùng .panel:where(> img) để kiểm tra quan hệ con trực tiếp.
Đáp án đúng: C

4. Một danh sách trộn li và phần tử khác cần tô màu các phần tử ở vị trí chẵn xét theo mọi anh em, không chỉ cùng loại thẻ. Bộ chọn nào?
A. Dùng :nth-of-type(2n) để xét vị trí giữa mọi phần tử anh em.
B. Dùng :nth-child(2n) để xét vị trí giữa mọi phần tử anh em.
C. Dùng :first-of-type(2n) để xét vị trí giữa mọi phần tử anh em.
D. Dùng :last-of-type(2n) để xét vị trí giữa mọi phần tử anh em.
Đáp án đúng: B

5. Một thư viện CSS muốn đặt style mặc định cho :where(.card, .tile) để khách hàng dễ ghi đè mà không tăng specificity. Nhận định nào đúng?
A. Bản thân bộ chọn :where() luôn đóng góp specificity bằng 0.
B. Bản thân bộ chọn :where() nhận specificity từ đối số mạnh nhất.
C. Bản thân bộ chọn :where() có specificity bằng một class.
D. Bản thân bộ chọn :where() có specificity bằng một ID.
Đáp án đúng: A

6. Một quy tắc dùng :is(#special, .notice) và thực tế chỉ khớp .notice; nhóm muốn biết specificity của bộ chọn. Nhận định nào đúng?
A. :is() lấy specificity của nhánh thực tế đang khớp.
B. :is() luôn chỉ thêm specificity như một pseudo-class.
C. :is() bỏ mọi specificity của đối số để dễ ghi đè.
D. :is() lấy specificity cao nhất trong danh sách đối số.
Đáp án đúng: D

7. Một bộ chọn :not(#blocked, .muted) được dùng trên một thẻ không có hai trạng thái đó. Specificity của :not() được tính thế nào?
A. Dựa trên đối số yếu nhất có mặt trong danh sách :not().
B. Dựa trên đối số có specificity mạnh nhất trong :not().
C. Chỉ tính pseudo-class :not như một class độc lập.
D. Không tính specificity vì đây là phủ định điều kiện.
Đáp án đúng: B

8. Một nút cần hiện viền focus khi trình duyệt xác định người dùng cần chỉ báo, thay vì luôn hiện sau mọi click chuột. Pseudo-class nào?
A. Dùng :focus-within để chỉ hiện viền sau phím Tab.
B. Dùng :active để luôn giữ viền khi tương tác bàn phím.
C. Dùng :focus-visible theo heuristic chỉ báo focus của trình duyệt.
D. Dùng :hover để nhận biết người dùng đang dùng bàn phím.
Đáp án đúng: C

9. Một rule CSS bình thường ở layer components đặt màu xanh, còn rule bình thường không nằm trong layer đặt màu đỏ cho cùng element. Rule nào ưu tiên?
A. Declaration bình thường không thuộc layer thắng rule có layer.
B. Declaration ở layer components luôn thắng rule không layer.
C. Declaration viết trước khi có @layer luôn có ưu tiên thấp.
D. Declaration có selector ngắn hơn luôn được ưu tiên cao.
Đáp án đúng: A

10. Một dự án có hai layer reset rồi components, cả hai khai báo cùng thuộc tính với !important cho một element và cùng specificity. Quy tắc nào đúng?
A. Declaration !important ở layer khai báo sớm hơn được ưu tiên.
B. Declaration !important ở layer khai báo muộn hơn được ưu tiên.
C. Declaration !important luôn bỏ qua thứ tự các layer.
D. Declaration !important luôn nhường cho style không layer.
Đáp án đúng: A

11. Một component có hai rule cùng origin, layer, importance và specificity nhưng khai báo màu khác nhau; không có @scope hoặc điều kiện khác. Rule nào thắng?
A. Rule xuất hiện trước trong thứ tự nguồn được ưu tiên.
B. Rule có ít thuộc tính hơn luôn được trình duyệt chọn.
C. Rule có tên class dài hơn được trình duyệt ưu tiên.
D. Rule xuất hiện sau trong thứ tự nguồn được ưu tiên.
Đáp án đúng: D

12. Một phần tử có style="color: blue" nhưng stylesheet của tác giả khai báo color: red !important và cùng áp dụng. Màu nào được chọn?
A. Màu xanh từ style inline luôn thắng mọi !important.
B. Màu xanh vì thuộc tính color có tính kế thừa.
C. Màu đỏ từ declaration !important của tác giả thắng.
D. Màu đỏ chỉ thắng nếu selector cũng chứa ID của thẻ.
Đáp án đúng: C

13. Một người dùng có stylesheet accessibility đặt màu chữ !important, trong khi CSS tác giả cũng đặt màu !important. Nguồn nào ưu tiên?
A. Author-origin !important có ưu tiên cao hơn user-origin.
B. Rule nào khai báo sau trong HTML được ưu tiên hơn cả.
C. Rule có nhiều class hơn luôn thắng mọi origin khác.
D. User-origin !important có ưu tiên cao hơn author-origin.
Đáp án đúng: D

14. Một phần tử con không khai báo color hoặc margin, còn cha khai báo cả hai; nhóm muốn biết giá trị nào thường tự kế thừa. Nhận định nào đúng?
A. Margin có thể kế thừa mặc định, color thì không kế thừa.
B. Cả color và margin đều luôn tự kế thừa từ phần tử cha.
C. Cả color và margin đều không nhận giá trị nào từ phần tử cha.
D. Color có thể kế thừa mặc định, margin thì không kế thừa.
Đáp án đúng: D

15. Một component dùng giá trị unset để khôi phục thuộc tính mà không biết trước nó có kế thừa mặc định hay không. unset có tác dụng gì?
A. Với thuộc tính kế thừa thì như inherit, còn lại như initial.
B. Với thuộc tính kế thừa thì như initial, còn lại như inherit.
C. Mọi thuộc tính dùng unset đều bị xóa khỏi cascade.
D. Mọi thuộc tính dùng unset đều nhận giá trị của user agent.
Đáp án đúng: A

16. Một card khai báo color: var(--accent, blue), nhưng không có --accent hợp lệ trong phạm vi của card. Màu fallback được chọn thế nào?
A. Fallback blue dùng khi --accent không có giá trị hợp lệ.
B. Giá trị transparent được dùng vì var không thể có fallback.
C. Giá trị currentColor được dùng trước khi thử fallback.
D. Giá trị inherit luôn được dùng thay cho chuỗi fallback.
Đáp án đúng: A

17. Một theme định nghĩa --surface ở phần tử cha và card con đọc biến bằng var(--surface), nhưng card không khai báo lại. Nhận định nào phù hợp?
A. Custom property thông thường không bao giờ có kế thừa.
B. Custom property chỉ đi từ con lên cha qua selector :has().
C. Custom property chỉ tồn tại trong selector đã khai báo nó.
D. Custom property thông thường được kế thừa từ phần tử cha.
Đáp án đúng: D

18. Một thẻ có width: 300px, padding: 20px mỗi bên và border: 2px; nhóm muốn tổng chiều rộng vẫn bằng 300px. CSS nào phù hợp?
A. Dùng box-sizing: content-box để width gồm cả padding và border.
B. Dùng box-sizing: border-box để width gồm cả padding và border.
C. Dùng display: inline để width tự gồm cả padding và border.
D. Dùng overflow: hidden để width tự gồm cả padding và border.
Đáp án đúng: B

19. Hai đoạn block theo luồng bình thường có margin dọc tiếp giáp, nhưng khoảng cách thực tế nhỏ hơn tổng hai margin. Nguyên nhân nào?
A. Margin dọc của block trong normal flow có thể bị collapse.
B. Margin dọc của mọi flex item đều được cộng rồi collapse.
C. Padding dọc của block trong normal flow có thể collapse.
D. Border dọc của block trong normal flow có thể collapse.
Đáp án đúng: A

20. Một phần tử được ẩn tạm thời nhưng vẫn phải giữ chỗ trong bố cục để các ô khác không dịch chuyển. Lựa chọn nào đúng?
A. Dùng display: none vì phần tử vẫn chiếm chỗ layout.
B. Dùng visibility: hidden vì phần tử vẫn chiếm chỗ layout.
C. Dùng position: absolute vì nó luôn giữ nguyên chỗ cũ.
D. Dùng content-visibility: hidden vì nó loại bỏ mọi chỗ.
Đáp án đúng: B

21. Một bảng có chiều cao giới hạn và muốn xuất hiện vùng cuộn khi nội dung vượt khung, nhưng không luôn hiển thị thanh cuộn. Cách nào?
A. Dùng overflow: visible trên vùng có kích thước giới hạn.
B. Dùng overflow: clip trên vùng có kích thước giới hạn.
C. Dùng overflow: auto trên vùng có kích thước giới hạn.
D. Dùng overflow: hidden trên vùng có kích thước giới hạn.
Đáp án đúng: C

22. Một nút nằm position: absolute nhưng đang được đặt theo toàn trang thay vì mép card chứa nó; card chưa thiết lập ngữ cảnh định vị. Sửa thế nào?
A. Đặt position: static lên card để làm containing block.
B. Đặt position: relative lên card để làm containing block.
C. Đặt display: contents lên card để làm containing block.
D. Đặt overflow: visible lên card để làm containing block.
Đáp án đúng: B

23. Một thanh công cụ dùng position: sticky; top: 0 nhưng bị giới hạn trong vùng cuộn của panel, không đi theo toàn viewport. Lý do nào?
A. Sticky luôn bám theo viewport bất kể ancestor cuộn.
B. Sticky chỉ hoạt động nếu phần tử có z-index dương.
C. Sticky tự chuyển thành position: fixed khi cuộn xa.
D. Sticky bám theo scroll container tổ tiên phù hợp với nó.
Đáp án đúng: D

24. Một nút fixed trong overlay lại di chuyển theo một vùng cha đã transform, dù nhóm nghĩ fixed luôn so với viewport. Giải thích nào?
A. Ancestor có transform không bao giờ ảnh hưởng phần tử fixed.
B. Ancestor có opacity: 1 luôn tạo containing block cho fixed.
C. Ancestor có transform có thể neo phần tử position: fixed.
D. Ancestor có font-size lớn sẽ đổi mốc tọa độ của fixed.
Đáp án đúng: C

25. Một modal có z-index rất lớn nhưng vẫn bị một thanh header che vì modal nằm trong stacking context thấp hơn header. Cách xử lý nào hợp lý?
A. Chỉ tăng z-index của modal đến giá trị lớn tùy ý.
B. Chỉ dùng !important cho z-index để vượt mọi ancestor.
C. Chỉ thêm opacity: .9 để modal vượt các context khác.
D. Xem stacking context của ancestor thay vì chỉ tăng z-index con.
Đáp án đúng: D

26. Một container flex đặt flex-direction: column trong giao diện viết ngang, nhưng justify-content không còn căn theo chiều ngang. Điều gì đúng?
A. Main axis vẫn nằm ngang với mọi giá trị flex-direction.
B. Main axis chuyển thành chiều dọc khi flex-direction là column.
C. Cross axis cũng chuyển thành chiều dọc khi dùng column.
D. justify-content luôn điều khiển chiều ngang của màn hình.
Đáp án đúng: B

27. Một hàng Flexbox dùng justify-content để căn giữa nội dung theo trục chính và muốn căn các item theo trục vuông góc. Thuộc tính nào?
A. Dùng align-items để căn các flex item theo cross axis.
B. Dùng flex-grow để căn các flex item theo cross axis.
C. Dùng align-content để căn mọi item của một hàng đơn.
D. Dùng justify-items để căn các flex item theo cross axis.
Đáp án đúng: A

28. Một thanh công cụ dùng display: flex và cần khoảng cách đều cố định giữa các nút, không thêm margin vào từng nút. Cách nào?
A. Dùng gap trên flex container để tạo khoảng cách giữa item.
B. Dùng padding trên flex container để tách từng item bên trong.
C. Dùng border-spacing trên flex container để cách các item.
D. Dùng line-height trên flex container để cách các item.
Đáp án đúng: A

29. Một thanh tag linh hoạt có các tag dài ngắn khác nhau, nhưng hiện mọi tag bị ép lên cùng một hàng và tràn khung. Thuộc tính nào?
A. Đặt flex-wrap: nowrap để item có thể chuyển sang hàng mới.
B. Đặt white-space: nowrap để item có thể chuyển sang hàng mới.
C. Đặt flex-wrap: wrap để item có thể chuyển sang hàng mới.
D. Đặt align-items: stretch để item có thể chuyển sang hàng mới.
Đáp án đúng: C

30. Một sidebar flex muốn phần nội dung chính dùng phần không gian dư theo tỷ lệ grow, nhưng không đặt kích thước tuyệt đối. Thuộc tính nào?
A. Dùng flex-shrink để phân phối phần không gian trống trên trục chính.
B. Dùng align-self để phân phối phần không gian trống trên trục chính.
C. Dùng justify-self để phân phối phần không gian trống trên trục chính.
D. Dùng flex-grow để phân phối phần không gian trống trên trục chính.
Đáp án đúng: D

31. Một flex item chứa chuỗi URL rất dài và không chịu thu nhỏ dưới chiều rộng nội dung, khiến cả layout tràn ngang. Biện pháp nào?
A. Đặt min-width: auto cho item để ép item co nhỏ hơn.
B. Đặt min-width: 0 cho item và xử lý xuống dòng khi cần.
C. Đặt max-width: none cho item để tự co nhỏ bên trong.
D. Đặt width: max-content để item không làm tràn khung.
Đáp án đúng: B

32. Một flex container có nhiều hàng sau khi wrap và còn không gian dư trên cross axis; nhóm muốn phân bố khoảng cách giữa các hàng. Thuộc tính nào?
A. Dùng align-items để phân phối các flex line trên cross axis.
B. align-content phân bố khoảng trống giữa các flex line.
C. Dùng justify-items để phân phối các flex line trên cross axis.
D. Dùng flex-basis để phân phối các flex line trên cross axis.
Đáp án đúng: B

33. Một danh sách Flexbox dùng order để thay đổi thứ tự trực quan của nút, nhưng thao tác Tab vẫn theo trình tự DOM cũ. Nhận định nào đúng?
A. Thuộc tính order luôn đổi thứ tự tab để khớp giao diện.
B. Thuộc tính order tự cập nhật thứ tự node trong tài liệu.
C. Thuộc tính order làm screen reader bỏ qua thứ tự nguồn.
D. Thuộc tính order không tự thay đổi thứ tự DOM hoặc bàn phím.
Đáp án đúng: D

34. Một layout Grid cần ba cột bằng nhau, đồng thời cho cột co theo khung thay vì giữ chiều rộng nội dung tối thiểu quá lớn. Cấu hình nào?
A. Dùng grid-template-columns: repeat(3, minmax(auto, 1fr)).
B. Dùng grid-template-columns: repeat(3, minmax(0, 1fr)).
C. Dùng grid-template-columns: repeat(3, minmax(max-content, 1fr)).
D. Dùng grid-template-columns: repeat(3, minmax(min-content, 1fr)).
Đáp án đúng: B

35. Một grid có track 1fr nhưng nội dung dài buộc track rộng hơn khung vì kích thước tối thiểu nội tại. Cách nào giúp track co được?
A. Đặt track thành minmax(0, 1fr) để bỏ sàn min-size auto.
B. Đặt track thành minmax(auto, 1fr) để bỏ sàn min-size auto.
C. Đặt track thành minmax(max-content, 1fr) để bỏ sàn auto.
D. Đặt track thành fit-content(100%) để xóa mọi min-size.
Đáp án đúng: A

36. Một danh sách card responsive dùng repeat(auto-fit, minmax(16rem, 1fr)), nhưng khi chỉ có một card, ô còn trống không giữ cột rỗng. Điều gì đúng?
A. auto-fill có thể co mọi track rỗng để item lấp không gian.
B. auto-fit có thể co các track rỗng để item lấp không gian.
C. auto-fit luôn giữ các track rỗng như auto-fill mặc định.
D. auto-fit chỉ áp dụng được khi grid có số hàng cố định.
Đáp án đúng: B

37. Một trang đặt lưới theo grid-template-areas nhưng thẻ sidebar không vào vùng mong muốn dù tên area đã khai báo. Thuộc tính item nào dùng để gắn vùng?
A. Gán grid-auto-flow: sidebar cho phần tử cần đặt vào vùng.
B. Gán grid-template: sidebar cho phần tử cần đặt vào vùng.
C. Gán grid-area: sidebar cho phần tử cần đặt vào vùng.
D. Gán justify-content: sidebar cho phần tử cần đặt vùng.
Đáp án đúng: C

38. Một grid thêm item vượt số hàng đã định nghĩa tường minh, khiến các hàng phát sinh có chiều cao không như thiết kế. Thuộc tính nào điều khiển?
A. Dùng grid-auto-rows để đặt kích thước cho hàng implicit.
B. Dùng grid-template-rows để đặt kích thước cho hàng implicit.
C. Dùng grid-row-start để đặt kích thước cho hàng implicit.
D. Dùng grid-auto-flow để đặt kích thước cho hàng implicit.
Đáp án đúng: A

39. Một grid có cả nhiều cột lẫn hàng và muốn khoảng cách 12px giữa các ô theo cả hai chiều, không chỉnh margin từng thẻ. Cách nào?
A. Đặt padding: 12px trên grid container để cách các track.
B. Đặt border-spacing: 12px lên grid để cách các track.
C. Đặt gap: 12px trên grid container để cách các track.
D. Đặt outline-offset: 12px lên grid để cách các track.
Đáp án đúng: C

40. Một ứng dụng muốn đổi số cột trang khi toàn bộ cửa sổ nhỏ hơn 600px, không phụ thuộc độ rộng riêng của card. Điều kiện nào?
A. Dùng @container (max-width: 600px) dựa trên viewport.
B. @media (max-width: 600px) so với chiều rộng viewport.
C. Dùng @supports (max-width: 600px) dựa trên viewport.
D. Dùng @page (max-width: 600px) dựa trên viewport width.
Đáp án đúng: B

41. Một component card cần đổi bố cục theo chiều rộng vùng chứa thay vì cửa sổ; container tổ tiên chưa được khai báo loại truy vấn. Cần gì?
A. Đặt container-type: inline-size trên vùng chứa cần đo.
B. Đặt display: contents trên vùng chứa cần đo kích thước.
C. Đặt position: relative trên vùng chứa cần đo kích thước.
D. Đặt overflow: auto trên vùng chứa để bật container query.
Đáp án đúng: A

42. Một quy tắc @container (min-width: 35rem) đặt bên trong CSS của card nhưng kết quả không dựa vào chính card; container query kích thước thường đo đâu?
A. Đo kích thước chính phần tử nhận rule của @container.
B. Đo kích thước viewport bất kể cây component chứa.
C. @container dùng kích thước ancestor đủ điều kiện.
D. Đo kích thước document root theo thứ tự cascade.
Đáp án đúng: C

43. Một trang có hai container lồng nhau và chỉ muốn truy vấn kích thước vùng có tên product, tránh chọn ancestor khác. Cú pháp nào?
A. Dùng @media product (min-width: 35rem) cho vùng đã đặt tên.
B. Dùng @supports product (min-width: 35rem) cho vùng đã đặt tên.
C. Dùng @layer product (min-width: 35rem) cho vùng đã đặt tên.
D. @container product (min-width: 35rem) nhắm container đặt tên.
Đáp án đúng: D

44. Một tiêu đề responsive phải co giãn theo viewport nhưng không bé dưới 1rem và không lớn hơn 2rem. Biểu thức nào?
A. Dùng font-size: min(1rem, 3vw, 2rem) để giới hạn.
B. Dùng font-size: max(1rem, 3vw, 2rem) để giới hạn.
C. Dùng font-size: clamp(1rem, 3vw, 2rem) để giới hạn.
D. Dùng font-size: calc(1rem, 3vw, 2rem) để giới hạn.
Đáp án đúng: C

45. Một hệ thống spacing cần kích thước độc lập với font-size từng component nhưng thay đổi khi người dùng chỉnh font-size gốc. Đơn vị nào?
A. rem dựa trên font-size của phần tử root.
B. Dùng em vì nó luôn tham chiếu kích thước chữ root.
C. Dùng ch vì nó luôn tham chiếu kích thước chữ root.
D. Dùng px vì nó luôn tham chiếu kích thước chữ root.
Đáp án đúng: A

46. Một trang đặt line-height: 1.5 ở body rồi có phần tử con dùng font-size lớn hơn, muốn tỷ lệ khoảng dòng vẫn giữ theo chữ riêng. Lựa chọn nào?
A. Dùng line-height tính bằng px để kế thừa hệ số tỷ lệ.
B. Dùng line-height bằng 1.5em để kế thừa hệ số tỷ lệ.
C. Dùng line-height bằng 150px để kế thừa hệ số tỷ lệ.
D. Dùng line-height không đơn vị để kế thừa hệ số tỷ lệ.
Đáp án đúng: D

47. Một trang dùng web font tải chậm nên văn bản bị vô hình trong lúc chờ và nhóm muốn hiện font dự phòng rồi đổi khi font về. Thuộc tính nào?
A. Dùng font-display: block trong @font-face để hiện fallback.
B. Dùng font-display: optional để luôn đổi font khi đã tải.
C. Dùng font-display: swap trong @font-face để hiện fallback.
D. Dùng font-display: auto để bắt buộc đổi font ngay khi tải.
Đáp án đúng: C

48. Một giao diện có URL rất dài làm cột bảng tràn khung, dù người dùng muốn chuỗi được ngắt ở nơi cần thiết. CSS nào phù hợp?
A. overflow-wrap: anywhere cho phép bẻ chuỗi dài.
B. Dùng overflow-wrap: normal để luôn ngắt chuỗi dài.
C. Dùng white-space: nowrap để luôn ngắt chuỗi dài.
D. Dùng text-overflow: clip để cho phép ngắt chuỗi dài.
Đáp án đúng: A

49. Một giao diện cần khoảng lề ở đầu chiều đọc tự thích ứng với tiếng Ả Rập RTL, thay vì cố định bên trái theo LTR. Thuộc tính nào?
A. Dùng margin-left để căn lề đầu theo hướng viết.
B. Dùng margin-block-start để căn lề đầu theo hướng viết.
C. Dùng padding-top để căn lề đầu theo hướng viết.
D. margin-inline-start theo chiều inline của văn bản.
Đáp án đúng: D

50. Một danh sách ảnh tải chậm, nhóm muốn dành không gian đúng tỷ lệ trước khi ảnh về để giảm dịch chuyển nội dung; CSS nào hữu ích?
A. Đặt object-fit: cover mà không giữ trước chỗ hình ảnh.
B. Đặt image-rendering: auto để tạo trước tỷ lệ ảnh.
C. Đặt aspect-ratio cùng kích thước một chiều đã xác định.
D. Đặt background-size: cover lên chính thẻ img.
Đáp án đúng: C

51. Một nút nền sáng với chữ xám nhạt khó đọc dù font đúng cỡ; nhóm muốn nâng khả năng tiếp cận nội dung. Hướng nào?
A. Giảm độ tương phản để chữ ít nổi bật trên nền hơn.
B. Tăng độ tương phản giữa chữ và nền ở các trạng thái nút.
C. Giảm cỡ chữ nhưng giữ màu sắc không đổi như hiện tại.
D. Chỉ thêm box-shadow để không cần sửa màu chữ và nền.
Đáp án đúng: B

52. Một nhóm xóa outline của mọi nút cho đẹp, khiến người dùng bàn phím không biết vị trí focus. Cách khắc phục nào?
A. Chỉ dùng :hover vì nó cũng báo vị trí khi bấm phím Tab.
B. Giữ chỉ báo focus rõ, có thể dùng :focus-visible.
C. Chỉ đổi cursor: pointer vì trình đọc màn hình sẽ biết.
D. Chỉ thêm transition để thay thế hoàn toàn focus indicator.
Đáp án đúng: B

53. Một trang có animation liên tục gây khó chịu cho người dùng đã chọn giảm chuyển động ở hệ điều hành. Quy tắc nào?
A. Dùng @media (prefers-color-scheme: dark) để giảm hiệu ứng.
B. Dùng @media (forced-colors: active) để giảm hiệu ứng.
C. Dùng prefers-reduced-motion: reduce để giảm hiệu ứng.
D. Dùng @media (hover: none) để tắt mọi chuyển động.
Đáp án đúng: C

54. Một theme muốn chọn bảng màu nền tối khi hệ điều hành người dùng ưu tiên dark mode, nhưng vẫn cho phép override thủ công. Điều kiện nào?
A. Dùng @media (prefers-reduced-motion: reduce) cho dark mode.
B. Dùng @media (orientation: portrait) cho màu mặc định.
C. Dùng @media (prefers-color-scheme: dark) cho màu mặc định.
D. Dùng @media (pointer: coarse) cho màu mặc định tối.
Đáp án đúng: C

55. Một component đã cung cấp màu riêng cho hai theme, nhưng control native và scrollbar của trình duyệt chưa phối màu phù hợp. Khai báo nào hữu ích?
A. Đặt color: light dark để báo theme được hỗ trợ.
B. Đặt background: light dark để báo theme được hỗ trợ.
C. Đặt filter: light dark để báo theme được hỗ trợ.
D. Đặt color-scheme: light dark để báo theme được hỗ trợ.
Đáp án đúng: D

56. Một ứng dụng chỉ hiện menu thao tác khi hover, khiến người dùng điện thoại khó sử dụng vì thiết bị không có hover thuận tiện. Cách kiểm tra nào?
A. Dùng @media (hover: hover) rồi chỉ hỗ trợ thao tác hover.
B. Dùng @media (orientation: landscape) để nhận biết touch.
C. Dùng @media (hover: none) và thiết kế đường tương tác khác.
D. Dùng @media (prefers-color-scheme: light) để nhận biết touch.
Đáp án đúng: C

57. Một trang có header, sidebar và bảng số liệu; khi in PDF cần ẩn điều hướng nhưng vẫn giữ nội dung chính. Cách nào?
A. Dùng @media screen và ẩn thành phần điều hướng khi in.
B. Dùng @media print và ẩn thành phần điều hướng không cần.
C. Dùng @container print và ẩn điều hướng khi tạo bản in.
D. Dùng @supports print và ẩn điều hướng khi tạo bản in.
Đáp án đúng: B

58. Một hóa đơn in ra thường bị ngắt đôi từng hàng trong bảng, khiến người đọc khó đối chiếu số liệu trên hai trang. Thuộc tính nào hữu ích?
A. Dùng break-before: always cho vùng không muốn chia trang.
B. Dùng overflow: hidden cho vùng không muốn bị chia trang.
C. Dùng page-break-after: always cho vùng không chia trang.
D. Dùng break-inside: avoid cho vùng không muốn bị chia trang.
Đáp án đúng: D

59. Một animation kéo thẻ ngang dùng left ở mỗi frame và gây nhiều lần layout; nhóm muốn giảm chi phí cập nhật bố cục. Hướng nào?
A. Ưu tiên animate transform thay vì left khi có thể áp dụng.
B. Ưu tiên animate width thay vì left để bỏ công việc layout.
C. Ưu tiên animate margin thay vì left để tránh mọi phép layout.
D. Ưu tiên animate height thay vì left để tránh mọi phép layout.
Đáp án đúng: A

60. Một trang có hàng trăm card nằm sâu ngoài viewport, cần giảm công việc render các card chưa hiển thị và dự trù chiều cao để hạn chế giật bố cục. Cách nào?
A. Dùng content-visibility: auto cùng contain-intrinsic-size.
B. Dùng visibility: hidden cùng height: auto cho mọi card.
C. Dùng display: none cùng height: auto cho mọi card.
D. Dùng opacity: 0 cùng height: auto để bỏ render card.
Đáp án đúng: A