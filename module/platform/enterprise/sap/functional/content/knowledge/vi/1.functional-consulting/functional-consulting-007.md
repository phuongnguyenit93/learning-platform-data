# Đánh giá tác động của một thay đổi đến các phân hệ liên quan

Một thay đổi trong SAP có thể bắt đầu từ một trường dữ liệu nhưng làm thay đổi cả số lượng, giá trị và cách vận hành của nhiều bộ phận. Đổi quy cách mua hàng có thể ảnh hưởng đến lượng nhập kho; lượng nhập kho lại ảnh hưởng đến kế hoạch sản xuất, khả năng giao hàng và chi phí quy đổi trên một đơn vị.

Vai trò của SAP functional là xác định **thay đổi lan đến đâu, theo quan hệ nào, với dữ liệu và chứng từ nào**, rồi đưa ra cách kiểm chứng. Kết quả đánh giá phải giúp người ra quyết định hiểu phạm vi triển khai, rủi ro, những điều cần chốt và bằng chứng cần có trước khi sử dụng thay đổi trong quy trình thực tế.

Bài học dùng tình huống nhà cung cấp đổi quy cách từ 12 xuống 10 chiếc/thùng. Đây là dữ liệu học tập. Bài không khẳng định mọi hệ thống SAP đều cho phép đổi trực tiếp một tỷ lệ quy đổi đang được sử dụng; khả năng thực hiện và phương án lưu trữ cần được kiểm tra trong thiết kế cụ thể.

## 1. Đánh giá tác động là trả lời những câu hỏi nào?

Một mô tả như “thay tỷ lệ quy đổi trong dữ liệu chủ” chỉ nói về thao tác dự kiến. Đánh giá tác động phải làm rõ nhiều hơn:

- Vì sao thay đổi, và kết quả kinh doanh mong muốn là gì?
- Đối tượng nào thay đổi, thuộc tổ chức và nhà cung cấp nào?
- Chứng từ mới, chứng từ đang mở và chứng từ đã hoàn tất sẽ dùng quy tắc nào?
- Những quy trình nào đọc, sao chép hoặc tính lại từ dữ liệu này?
- Số lượng, giá trị, tài khoản, đối tượng chi phí và báo cáo nào có thể thay đổi?
- Có dữ liệu được trao đổi với hệ thống khác hoặc thiết bị vận hành không?
- Cần kiểm thử gì và bằng chứng nào để kết luận hành vi đáp ứng yêu cầu?
- Nếu triển khai không đạt, có thể khôi phục phần nào và phần nào phải xử lý bằng nghiệp vụ bù trừ?

Đánh giá tác động không đồng nghĩa với việc liệt kê mọi phân hệ có trong doanh nghiệp. Mỗi kết luận phải có một đường liên kết hoặc căn cứ. Một phân hệ có thể bị ảnh hưởng trực tiếp, bị ảnh hưởng gián tiếp, không bị ảnh hưởng trong phạm vi đã xác nhận, hoặc còn thiếu thông tin để kết luận.

## 2. Phân biệt phạm vi kỹ thuật và phạm vi nghiệp vụ

Một đối tượng dữ liệu có thể được dùng tại nhiều nơi. Ngược lại, một yêu cầu nghiệp vụ có thể cần nhiều đối tượng cấu hình, dữ liệu và chương trình cùng thay đổi.

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Đối tượng thay đổi | Sửa dữ liệu hoặc quy tắc nào? | Quan hệ giữa đơn vị mua thùng và đơn vị tồn chiếc |
| Nơi sử dụng | Quy trình nào sử dụng quan hệ đó? | Tạo đơn mua, nhận hàng, hóa đơn, giao tiếp nhận hàng |
| Kết quả nghiệp vụ | Đại lượng hoặc trạng thái nào thay đổi? | Số chiếc nhận trên mỗi thùng, chi phí quy đổi trên mỗi chiếc |
| Trách nhiệm | Ai xác nhận kết quả? | Mua hàng, kho, kế hoạch, kế toán và người phụ trách tích hợp |

Không dùng số lượng đối tượng kỹ thuật để đo quy mô tác động. Một thay đổi nhỏ có thể ảnh hưởng nhiều giao dịch; một thay đổi gồm nhiều đối tượng kỹ thuật có thể chỉ phục vụ một phạm vi nghiệp vụ hẹp.

Cũng không mặc định rằng cấu hình chuyển được giữa các môi trường thì dữ liệu chủ, chứng từ đang mở và hệ thống nhận dữ liệu đã đồng bộ. Các nhóm đối tượng này có thể cần cách triển khai và kiểm chứng khác nhau.

## 3. Chốt đường cơ sở trước khi phân tích

Đường cơ sở là trạng thái được dùng để so sánh trước và sau thay đổi. Nếu mỗi người đang hình dung một trạng thái khác nhau, đánh giá tác động sẽ không nhất quán.

Một bản mô tả đường cơ sở nên có:

| Nội dung | Cần xác định |
|---|---|
| Quy trình hiện tại | Các bước, vai trò và điểm ghi nhận số lượng/giá trị |
| Dữ liệu hiện tại | Đơn vị, tỷ lệ, nguồn giá, thuộc tính có liên quan |
| Phạm vi tổ chức | Mã công ty, nhà máy, kho hoặc phạm vi mua hàng |
| Chứng từ còn hiệu lực | Chứng từ đang mở, nhận một phần, lập hóa đơn một phần, đã hoàn tất |
| Giao tiếp | Hệ thống nào gửi/nhận dữ liệu và dùng đơn vị nào |
| Báo cáo | Các chỉ tiêu đang được đối chiếu và cách tính |
| Thời điểm | Ngày chốt dữ liệu và mốc dự kiến áp dụng thay đổi |

Không cần thu thập tất cả dữ liệu trong hệ thống. Hãy bắt đầu từ dữ liệu có thể làm thay đổi kết luận và giữ được khóa truy vết đến chứng từ cụ thể.

## 4. Tình huống xuyên suốt: thay quy cách mua hàng

### 4.1. Yêu cầu từ mua hàng

Nhà cung cấp NCC01 thông báo thay quy cách đóng gói của vật tư VT01 từ 12 chiếc/thùng thành 10 chiếc/thùng. Doanh nghiệp vẫn quản lý tồn kho theo chiếc. Giá mua cho mỗi thùng vẫn là 120.000 VND.

Yêu cầu nghiệp vụ đã được giả định thống nhất cho bài:

- Chỉ áp dụng quy cách mới cho đơn mua mới được xác định thuộc phạm vi hiệu lực mới.
- Đơn mua cũ tiếp tục được thực hiện theo quy cách đã thỏa thuận: 12 chiếc/thùng.
- Không diễn giải lại chứng từ đã ghi sổ chỉ vì thay đổi dữ liệu sau đó.
- Nhận hàng, hóa đơn và dữ liệu gửi ra ngoài phải dùng đúng quy cách của đơn mua được tham chiếu.

“Đơn mua mới” phải được định nghĩa trong triển khai thực tế: dựa trên ngày tạo, thời điểm được phê duyệt, loại hợp đồng hay một dấu hiệu xác định khác. Bài sử dụng hai đơn mua có phân loại rõ để tập trung vào đánh giá tác động, thay vì giả định một cơ chế hiệu lực mặc định.

### 4.2. Bộ dữ liệu

| Đối tượng | Trước thay đổi hoặc trạng thái hiện tại |
|---|---|
| Mã công ty / nhà máy / kho | C100 / P01 / K01 |
| Nhà cung cấp / vật tư | NCC01 / VT01 |
| Đơn vị tồn kho | Chiếc |
| Đơn vị mua theo mô tả nghiệp vụ | Thùng |
| Quy cách cũ | 1 thùng = 12 chiếc |
| Quy cách mới | 1 thùng = 10 chiếc |
| Giá mỗi thùng | 120.000 VND |
| Đơn mua cũ PO01, dòng 10 | 10 thùng, giá trị 1.200.000 VND |
| Đã nhận và lập hóa đơn theo PO01 | 4 thùng = 48 chiếc, giá trị 480.000 VND |
| Còn mở theo PO01 | 6 thùng = 72 chiếc, giá trị 720.000 VND |
| Đơn mua mới dự kiến PO02, dòng 10 | 10 thùng theo quy cách mới, giá trị 1.200.000 VND |

Giả định tính giá trị trong bài:

1. Mua hàng nhập kho có định giá, giá trị nhận được tính bằng lượng thùng nhận nhân giá thùng trên đơn mua trong mô hình minh họa.
2. Không có thuế, vận chuyển, chiết khấu, ngoại tệ, chênh lệch giá hóa đơn hoặc điều chỉnh định giá.
3. Ngoài các nghiệp vụ được nêu, không có tồn đầu, xuất dùng, trả hàng, hủy chứng từ hoặc thanh toán.
4. Các kỳ ghi sổ phù hợp. Phần đã nhận của PO01 đã lập hóa đơn đúng giá, chưa thanh toán.
5. Mã “thùng” ở đây mô tả đơn vị nghiệp vụ. Cách biểu diễn hai quy cách bằng đơn vị, dữ liệu đối tác hoặc đối tượng khác phải được thiết kế sau khi xác nhận khả năng hệ thống.

Trong hệ thống thực tế, phương pháp định giá và cấu hình liên quan có thể tạo cách ghi nhận giá trị hoặc chênh lệch khác. Phải xác nhận các yếu tố đó trước khi dùng con số minh họa làm kỳ vọng bút toán thực tế.

### 4.3. Tính thay đổi trước khi mở cấu hình

```text
Chi phí mua quy đổi theo quy cách cũ:
120.000 / 12 = 10.000 VND/chiếc

Chi phí mua quy đổi theo quy cách mới:
120.000 / 10 = 12.000 VND/chiếc

Mức tăng chi phí mua quy đổi:
(12.000 - 10.000) / 10.000 = 20%
```

Giá thùng không đổi, nhưng mỗi thùng ít hơn 2 chiếc. Cùng 10 thùng, nguồn cung giảm từ 120 xuống 100 chiếc, tức giảm khoảng 16,67% về lượng.

Không được vì hai đơn cùng có giá trị 1.200.000 VND mà kết luận tác động tài chính hoặc vận hành bằng không. Giá trị tổng đơn, lượng hàng và chi phí quy đổi trên đơn vị là những đại lượng khác nhau.

Chi phí mua quy đổi 12.000 VND/chiếc cũng chưa tự chứng minh rằng mọi lần xuất kho sau thay đổi sẽ có giá vốn đúng 12.000 VND/chiếc. Giá trị xuất kho còn phụ thuộc phương pháp định giá, tồn hiện hữu và các yếu tố thiết kế có liên quan.

## 5. Lần theo đường lan truyền tác động

Bắt đầu từ đối tượng thay đổi, rồi đi theo nơi sử dụng dữ liệu.

```mermaid
flowchart LR
    C[Quy cách mua: 12 xuống 10 chiếc/thùng] --> P[Đơn mua mới và đơn mua đang mở]
    P --> G[Nhận hàng và lượng tồn theo chiếc]
    P --> I[Hóa đơn và đối chiếu nhận - hóa đơn]
    G --> F[Giá trị kho và GR/IR]
    I --> A[Công nợ phải trả]
    G --> M[Kế hoạch vật tư và nguồn cung]
    M --> R[Sản xuất và khả năng đáp ứng bán hàng]
    C --> X[Giao tiếp, nhãn, thiết bị và báo cáo]
    F --> K[Phân tích chi phí theo thiết kế]
```

Mũi tên thể hiện đường cần kiểm tra, không khẳng định tất cả đối tượng đều phải sửa. Ví dụ, định mức sản xuất quản lý bằng chiếc có thể giữ nguyên; điều thay đổi là lượng chiếc mà một đơn mua theo thùng sẽ cung cấp.

### 5.1. Mua hàng: đơn vị, giá và chứng từ đang mở

Các điểm cần đánh giá:

- Quy cách nằm ở đâu và được lấy khi nào: tạo đơn, thay đổi dòng, nhận hàng hay một bước khác?
- Dòng đơn mua có lưu được tỷ lệ riêng để giữ quy cách cũ không?
- Việc sao chép đơn mua cũ thành đơn mới có kéo theo tỷ lệ cũ không?
- Một thay đổi dòng trên đơn cũ có khiến hệ thống xác định lại tỷ lệ ngoài ý muốn không?
- Hợp đồng, lịch giao hoặc thông tin mua hàng có cần phân biệt hai quy cách không?
- Giá là giá một thùng hay giá cho một số lượng đơn vị khác?

Mục tiêu là chứng minh PO01 tiếp tục nhận 6 thùng thành 72 chiếc, trong khi PO02 nhận 10 thùng thành 100 chiếc. Nếu phương án sửa dữ liệu chung không giữ được hai hành vi đồng thời, phương án đó chưa đáp ứng yêu cầu.

Cần đánh giá cách biểu diễn hai quy cách bằng chức năng đang có. Có thể cần phân biệt đơn vị đóng gói, nguồn dữ liệu mua hoặc đối tượng hàng hóa nếu bản chất hàng đã khác. Không tự chọn đổi mã vật tư, đổi đơn vị cơ sở hoặc sửa hàng loạt chứng từ trước khi xác định đúng ý nghĩa nghiệp vụ và khả năng hệ thống.

### 5.2. Kho và logistics: số lượng thực nhận

Kho phải biết “một thùng” trong lần giao cụ thể chứa bao nhiêu chiếc. Nếu thiết bị hoặc phiếu nhận chỉ ghi 6 thùng mà không phân biệt quy cách, người dùng có thể nhận sai lượng theo chiếc.

Các đối tượng cần xem xét gồm hướng dẫn nhận hàng, nhãn, mã quét, dữ liệu báo trước giao hàng và giao tiếp với hệ thống quản lý kho nếu có. Không mặc định kho ngoài SAP sẽ tự nhận biết tỷ lệ mới sau khi dữ liệu trong SAP thay đổi.

Một ca lỗi có tác động rõ ràng:

```text
PO01 cũ còn 6 thùng.
Đúng theo hợp đồng cũ: 6 × 12 = 72 chiếc.
Nếu nhận nhầm theo tỷ lệ mới: 6 × 10 = 60 chiếc.
Sai lệch ghi nhận: thiếu 12 chiếc so với quy cách của PO01.
```

Người điều tra cần phân biệt ghi nhận sai với nhà cung cấp thực giao thiếu. Hai nguyên nhân này cần cách xử lý khác nhau dù báo cáo đều thể hiện thiếu 12 chiếc.

### 5.3. Tài chính: số tiền có thể đúng nhưng quan hệ lượng sai

Theo mô hình của bài, phần nhận còn lại của PO01 có giá trị 720.000 VND. Nếu lượng bị đổi nhầm thành 60 chiếc nhưng giá trị vẫn là 720.000 VND, một phép kiểm tra chỉ so tổng tiền với đơn mua có thể không phát hiện sai quy cách.

Cần đối chiếu đồng thời:

- Số thùng, tỷ lệ quy đổi và số chiếc.
- Giá trị nhận, giá trị hóa đơn và phần còn lại chưa lập hóa đơn.
- Tài khoản hàng tồn, GR/IR và công nợ liên quan.
- Tham chiếu chứng từ và dữ liệu có hiệu lực tại lúc xử lý.

Nếu các phần còn lại được thực hiện đúng và mọi hàng nhận đều được lập hóa đơn, tổng của cả PO01 và PO02 là:

| Đại lượng | Kết quả trong phạm vi giả định |
|---|---:|
| Lượng PO01 | 10 × 12 = 120 chiếc |
| Lượng PO02 | 10 × 10 = 100 chiếc |
| Tổng tồn do hai đơn tạo ra | 220 chiếc |
| Tổng giá trị nhận | 2.400.000 VND |
| Tổng công nợ chưa thanh toán | Có 2.400.000 VND |
| GR/IR sau khi toàn bộ lượng đã có hóa đơn đúng giá | 0 VND |

Đây là số tổng đã bao gồm 48 chiếc và 480.000 VND nhận trước thay đổi. Không cộng phần đó thêm một lần nữa.

Kết quả GR/IR bằng không không đủ để khẳng định quy cách đúng. Nếu cả nhận hàng và hóa đơn cùng dùng tỷ lệ sai, một số phép đối chiếu giá trị vẫn có thể khớp. Phải kiểm tra cả căn cứ lượng và chứng từ gốc.

### 5.4. Kiểm soát chi phí: thay đổi căn cứ phân tích

Chi phí mua quy đổi tăng 20% có thể ảnh hưởng đến kế hoạch chi phí, so sánh nhà cung cấp và giải thích biến động. Tuy nhiên, không tự đổi định mức, giá kế hoạch hoặc cách phân bổ chỉ vì nhận được thông báo quy cách mới.

Cần xác định báo cáo đang so theo thùng hay chiếc. Nếu so giá mỗi thùng, báo cáo có thể cho rằng giá không đổi. Nếu mục tiêu là chi phí để có một chiếc sử dụng được, phải quy đổi cùng đơn vị và cùng phạm vi chi phí.

Đối với bút toán chi phí thực tế hoặc chênh lệch, cần xem phương pháp định giá, đối tượng nhận chi phí và thời điểm ghi nhận đang áp dụng. Phân tích tác động phải tách phép tính kinh tế theo đơn vị khỏi kết luận về bút toán chi phí.

### 5.5. Kế hoạch và sản xuất: nguồn cung theo đơn vị sử dụng

Giả sử một kế hoạch độc lập cần 110 chiếc, chỉ được đáp ứng bằng đơn mới 10 thùng và không có nguồn cung khả dụng khác:

```text
Kỳ vọng cũ: 10 × 12 = 120 chiếc → dư 10 chiếc so với nhu cầu.
Quy cách mới: 10 × 10 = 100 chiếc → thiếu 10 chiếc so với nhu cầu.
```

Đây là ví dụ lập kế hoạch riêng để thấy tác động, không cộng với tồn 48 chiếc của PO01 trong bộ dữ liệu trước.

Định mức sản xuất bằng chiếc có thể vẫn đúng. Điều cần kiểm tra là nguồn cung từ đơn mua được quy đổi thế nào và báo cáo thiếu vật tư có cập nhật đúng không. Nếu đơn vị tiêu hao, đóng gói hoặc quá trình cấp phát cũng dùng thùng, phạm vi đánh giá phải mở rộng đến những đối tượng đó.

### 5.6. Bán hàng: khả năng đáp ứng và cách đóng gói

Nếu bán VT01 theo chiếc và giá bán theo chiếc giữ nguyên, không có cơ sở tự sửa giá bán chỉ từ thay đổi quy cách mua. Tuy nhiên, lượng nguồn cung giảm có thể làm thay đổi khả năng đáp ứng đơn bán hoặc kế hoạch giao hàng.

Nếu bán theo thùng, phải xác nhận “thùng bán” có cùng quy cách với “thùng mua” không. Không dùng một tên đơn vị để mặc định mọi khâu đều cùng tỷ lệ. Nhãn, cam kết với khách hàng và cách tính giá có thể cần một quyết định riêng.

## 6. Lập ma trận tác động có kết luận và bằng chứng

Ma trận nên đủ cụ thể để giao việc. Tránh ghi chung “FI có ảnh hưởng” hoặc “PP không ảnh hưởng”.

| Phạm vi | Tác động cần xác nhận | Phân loại ban đầu | Người cùng xác nhận | Bằng chứng cần có |
|---|---|---|---|---|
| Dữ liệu mua | Quy cách cũ và mới cùng tồn tại đúng phạm vi | Trực tiếp | Mua hàng, dữ liệu chủ | Nguồn tỷ lệ và giá trên hai loại đơn |
| Đơn đang mở | PO01 vẫn nhận 6 thùng thành 72 chiếc | Trực tiếp | Mua hàng, kho | Ca nhận phần còn lại của đơn cũ |
| Kho | PO02 nhận 10 thùng thành 100 chiếc | Trực tiếp | Kho | Chứng từ nhận, tồn theo chiếc, dữ liệu quét nếu có |
| FI | Giá trị nhận, công nợ và GR/IR đối chiếu được | Trực tiếp | Kế toán | Dòng bút toán và đối chiếu theo chứng từ |
| CO/phân tích chi phí | Chi phí quy đổi không bị so sánh sai đơn vị | Trực tiếp hoặc gián tiếp tùy báo cáo | Kiểm soát chi phí | Báo cáo so cùng đơn vị và căn cứ giá trị |
| Kế hoạch/sản xuất | Nguồn cung theo chiếc giảm đúng | Gián tiếp qua lượng cung | Kế hoạch, sản xuất | Kết quả cung–cầu trên bộ dữ liệu xác định |
| Bán hàng | Khả năng đáp ứng hoặc quy cách bán có thay đổi không | Cần xác nhận phạm vi | Bán hàng | Đơn vị bán, quy tắc đóng gói và kết quả kiểm tra |
| Tích hợp | Hệ thống nhận biết đúng quy cách của từng đơn | Chưa kết luận nếu chưa biết nơi sử dụng | Người phụ trách tích hợp, kho | Thông điệp gửi/nhận và kết quả xử lý |

Cột phân loại ban đầu được cập nhật sau kiểm tra. “Chưa kết luận” là trạng thái có hành động tiếp theo, không phải kết luận rằng không có ảnh hưởng.

Một kết luận “không bị ảnh hưởng” nên ghi điều kiện. Ví dụ: “Định mức bằng chiếc giữ nguyên trong phạm vi vật tư và công đoạn đã xác nhận; không dùng thùng làm đơn vị tiêu hao.” Điều này giúp người đọc biết khi nào cần đánh giá lại.

## 7. Tách chứng từ mới, đang mở và đã hoàn tất

Đây thường là phần quyết định chất lượng phương án.

| Nhóm | Chính sách mục tiêu trong tình huống | Câu hỏi kiểm tra |
|---|---|---|
| Chứng từ mới thuộc quy cách mới | Dùng 10 chiếc/thùng | Cách xác định đúng phạm vi mới là gì? |
| Đơn cũ chưa nhận | Giữ 12 chiếc/thùng | Tỷ lệ được giữ tại đâu và còn hiệu lực khi nhận không? |
| Đơn cũ nhận/lập hóa đơn một phần | Phần còn lại vẫn theo 12 chiếc/thùng | Đổi dữ liệu có làm tính lại phần còn lại hoặc phần đã nhận không? |
| Chứng từ đã hoàn tất | Giữ ý nghĩa và giá trị lịch sử | Báo cáo đọc dữ liệu lưu hay đọc lại tỷ lệ hiện tại? |
| Bản nháp, mẫu hoặc đơn sao chép | Phân loại theo chính sách đã chốt | Sao chép có kéo theo quy cách không phù hợp không? |

Không nên dùng một mốc ngày duy nhất để thay thế việc xác định trạng thái. Một đơn tạo trước mốc nhưng được sửa sau mốc vẫn cần một chính sách rõ ràng.

Nếu nghiệp vụ quyết định đàm phán đổi cả đơn cũ sang quy cách mới, đó là thay đổi phạm vi so với tình huống này. Khi đó phải đánh giá lại lượng còn mở, giá, cam kết với nhà cung cấp, phê duyệt và tính nhất quán với phần đã thực hiện. Không âm thầm coi đó là hệ quả của việc cập nhật dữ liệu chủ.

## 8. Chuyển rủi ro thành kiểm soát và kiểm thử

Một rủi ro tốt cần có sự kiện gây lỗi và hậu quả cụ thể.

| Rủi ro | Hậu quả | Kiểm soát/kiểm chứng |
|---|---|---|
| Đơn cũ nhận theo tỷ lệ mới | Sai lượng tồn và thiếu nguồn cung so với hợp đồng | Nhận phần còn lại PO01, phải ra 72 chiếc |
| Đơn mới sao chép tỷ lệ cũ | Ghi nhận thừa nguồn cung | Tạo đơn mới từ đơn cũ và kiểm tra tỷ lệ đích |
| Thiết bị kho vẫn dùng tỷ lệ cũ | SAP và kho ngoài ghi nhận khác lượng | Đối chiếu thông điệp cùng chứng từ và lượng theo chiếc |
| Báo cáo đọc lại tỷ lệ hiện tại cho quá khứ | Diễn giải sai lịch sử | So dữ liệu chứng từ cũ trước/sau thay đổi |
| Chỉ kiểm tra số tiền | Bỏ lọt sai lượng | Ca kiểm thử kiểm cả thùng, tỷ lệ, chiếc và giá trị |
| Kế hoạch vẫn coi 10 thùng bằng 120 chiếc | Thiếu vật tư nhưng báo cáo không phát hiện | Ca nhu cầu 110 chiếc, nguồn cung mới phải là 100 |

Ưu tiên theo mức độ tác động, khả năng xảy ra và khả năng phát hiện trong bối cảnh doanh nghiệp. Không cần tạo điểm số chính xác giả tạo khi chưa có dữ liệu. Những lỗi làm sai tồn kho, công nợ hoặc nguồn cung trọng yếu cần có người sở hữu và bằng chứng kiểm tra rõ ràng.

### Bộ kiểm thử tối thiểu có ý nghĩa

1. **Đường đi mới:** tạo PO02 theo quy cách mới, nhận 10 thùng thành 100 chiếc và lập hóa đơn đúng giá.
2. **Đơn đang mở:** nhận nốt PO01, 6 thùng thành 72 chiếc, giá trị 720.000 VND theo mô hình bài.
3. **Lịch sử:** 4 thùng đã nhận của PO01 vẫn được giải thích là 48 chiếc, giá trị 480.000 VND.
4. **Sao chép và thay đổi:** tạo đơn mới từ mẫu cũ hoặc sửa dòng đơn, kiểm tra cơ chế chọn quy cách.
5. **Tích hợp:** cùng một lần nhận cho ra cùng lượng theo chiếc ở các hệ thống có liên quan.
6. **Giá trị:** đối chiếu tồn kho, GR/IR và công nợ theo chứng từ, đơn vị và thời điểm nhất quán.
7. **Kế hoạch:** nguồn cung 10 thùng mới là 100 chiếc; không dùng nhầm 120 chiếc.
8. **Ngoài phạm vi:** một vật tư hoặc nhà cung cấp không thuộc thay đổi vẫn dùng quy tắc đã được xác nhận cho nó.

Các ca độc lập cần dữ liệu riêng hoặc trạng thái đầu vào được khôi phục rõ ràng. Nếu dùng một chuỗi kiểm thử liên tiếp, ghi số lượng và giá trị sau từng bước để tránh cộng dồn ngoài ý muốn.

## 9. Chuẩn bị chuyển đổi và phương án khôi phục

Đánh giá tác động phải nhìn đến thời điểm áp dụng, không chỉ môi trường thử nghiệm.

Một kế hoạch chuyển đổi nên xác định:

- Thời điểm chốt danh sách chứng từ cũ và cách nhận biết chứng từ thuộc quy cách mới.
- Thứ tự cập nhật các đối tượng cần thiết và người chịu trách nhiệm.
- Cách đồng bộ dữ liệu, nhãn, giao tiếp và hướng dẫn vận hành.
- Các bước kiểm tra ngay sau áp dụng bằng một số trường hợp đại diện.
- Cách theo dõi sai lệch lượng, giá trị và nguồn cung trong giai đoạn đầu.

Khôi phục cần phân biệt hai trường hợp:

**Chưa phát sinh giao dịch theo quy cách mới:** có thể cân nhắc hoàn nguyên dữ liệu hoặc cấu hình theo phương án đã kiểm tra. Vẫn phải xử lý các bản sao, bộ nhớ đệm hoặc hệ thống nhận dữ liệu nếu có.

**Đã có giao dịch theo quy cách mới:** đổi tỷ lệ trở lại không tự đảo chứng từ, tồn kho hoặc công nợ đã phát sinh. Có thể cần giữ nguyên lịch sử, ngừng tạo giao dịch mới trong phạm vi lỗi, xác định các chứng từ bị ảnh hưởng và thực hiện sửa/hủy/ghi nhận lại theo quy trình được phép.

Không thiết kế “hoàn nguyên” bằng cách sửa trực tiếp dữ liệu lịch sử để số liệu trông như chưa từng thay đổi. Phương án xử lý phải bảo toàn được truy vết và tác động kế toán phù hợp.

## 10. Hồ sơ đánh giá đủ để ra quyết định

Một bản đánh giá không cần dài nếu giữ được chuỗi lập luận. Có thể dùng cấu trúc:

```text
Mục tiêu thay đổi:
Phạm vi và điều kiện hiệu lực:
Đường cơ sở:
Hành vi mục tiêu:
Đối tượng dữ liệu/cấu hình/chứng từ liên quan:
Tác động trực tiếp và gián tiếp:
Chính sách cho chứng từ đang mở và lịch sử:
Rủi ro, biện pháp kiểm soát và người sở hữu:
Quyết định còn mở:
Bộ kiểm thử và bằng chứng chấp nhận:
Kế hoạch chuyển đổi, giám sát và khôi phục:
```

Với tình huống này, một quyết định còn mở quan trọng là **cách hệ thống cùng lúc giữ 12 chiếc/thùng cho PO01 và 10 chiếc/thùng cho PO02**. Chưa xác nhận được cơ chế đó thì chưa thể kết luận phương án cập nhật dữ liệu đã sẵn sàng triển khai.

Một quyết định khác là phạm vi bán theo thùng: nếu doanh nghiệp có giao dịch đó, cần xác định quy cách bán độc lập hay cùng thay đổi. Không để câu hỏi này biến mất chỉ vì người yêu cầu ban đầu thuộc bộ phận mua hàng.

Functional tổng hợp và làm rõ quan hệ; chủ quy trình, người phụ trách dữ liệu và đại diện các phân hệ xác nhận quyết định thuộc trách nhiệm của họ. Người thực hiện kỹ thuật cùng kiểm tra tính khả thi, thay vì chỉ nhận một yêu cầu “đổi 12 thành 10”.

## 11. Bài tập tự thực hành

Dùng tình huống độc lập sau, không cộng vào PO01 hoặc PO02:

- Vật tư VT02 quản lý theo chiếc.
- Quy cách cũ: 8 chiếc/hộp; mới: 6 chiếc/hộp.
- Giá mỗi hộp giữ nguyên 96.000 VND.
- Đơn cũ PO03: 12 hộp; đã nhận 5 hộp, còn 7 hộp theo quy cách cũ.
- Đơn mới PO04: 12 hộp theo quy cách mới.
- Cùng các giả định giản lược về giá trị như phần minh họa.

Trước khi xem phần đối chiếu, hãy:

1. Tính lượng đã nhận và còn lại của đơn cũ.
2. Tính lượng của đơn mới và chi phí mua quy đổi trên mỗi chiếc trước/sau thay đổi.
3. Nếu đơn cũ nhận nốt theo tỷ lệ mới, lượng ghi nhận sai bao nhiêu?
4. Nêu một tác động trực tiếp đến kho, một tác động đến phân tích chi phí và một tác động gián tiếp đến kế hoạch.
5. Viết một tiêu chí chấp nhận bảo vệ đơn cũ và một tiêu chí cho đơn mới.

### Tự đối chiếu

```text
PO03 đã nhận = 5 × 8 = 40 chiếc.
PO03 còn nhận = 7 × 8 = 56 chiếc.
PO03 tổng lượng = 12 × 8 = 96 chiếc.

PO04 lượng theo quy cách mới = 12 × 6 = 72 chiếc.
Chi phí mua quy đổi cũ = 96.000 / 8 = 12.000 VND/chiếc.
Chi phí mua quy đổi mới = 96.000 / 6 = 16.000 VND/chiếc.
Mức tăng = (16.000 - 12.000) / 12.000 ≈ 33,33%.
```

Nếu nhận nốt PO03 theo tỷ lệ mới, 7 hộp bị đổi thành 42 chiếc thay vì 56 chiếc, ghi nhận thiếu 14 chiếc so với quy cách đơn cũ.

Kho cần phân biệt quy cách từng đơn khi nhận. Phân tích chi phí cần so cùng đơn vị chiếc để thấy mức tăng khoảng 33,33%. Kế hoạch phải nhận biết đơn mới chỉ cung cấp 72 chiếc thay vì 96 chiếc nếu trước đó dùng quy cách cũ.

Tiêu chí cho đơn cũ: cho trước PO03 còn mở 7 hộp theo quy cách 8 chiếc/hộp; khi nhận đủ phần còn lại sau mốc áp dụng quy cách mới; thì lượng tăng kho là 56 chiếc và giá trị nhận theo mô hình bài là 672.000 VND.

Tiêu chí cho đơn mới: khi nhận đủ PO04 12 hộp theo quy cách 6 chiếc/hộp; thì lượng tăng kho là 72 chiếc và giá trị nhận theo mô hình bài là 1.152.000 VND. Phải kiểm cả lượng lẫn giá trị.

## 12. Dấu hiệu đánh giá đã đủ rõ

Một đánh giá có thể hỗ trợ quyết định khi người đọc thấy được đường đi từ thay đổi ban đầu đến kết quả ở từng quy trình liên quan, phân biệt được giao dịch cũ với mới và biết bằng chứng nào xác nhận kết luận.

Nếu vẫn còn một phân hệ ghi “có thể ảnh hưởng” mà không có câu hỏi, người xác nhận hoặc cách kiểm tra, công việc chưa được khoanh đủ rõ. Nếu mọi tác động đều gắn với dữ liệu, chứng từ, công thức và tiêu chí kiểm thử, đội triển khai có thể chọn phương án và tổ chức thực hiện dựa trên cùng một cách hiểu.