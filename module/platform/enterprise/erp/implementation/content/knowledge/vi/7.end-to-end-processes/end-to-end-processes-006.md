# Quản lý tài sản từ ghi tăng đến khấu hao, điều chuyển và thanh lý trên ERP

## 1. Mục tiêu và phạm vi của quy trình xuyên suốt

Trong triển khai **ERP_IMPLEMENTATION**, quản lý tài sản cố định là một quy trình liên phòng ban nối **mua sắm, dự án đầu tư, quản lý hiện vật, kế toán, bộ phận sử dụng và kiểm soát nội bộ**. Một tài sản có thể bắt đầu từ đề nghị mua, đi qua hợp đồng và hóa đơn, được lắp đặt và nghiệm thu, rồi mới được ghi tăng vào sổ tài sản. Trong thời gian sử dụng, tài sản được khấu hao, thay đổi người quản lý hoặc địa điểm, có thể phát sinh nâng cấp, kiểm kê và cuối cùng được bán, thanh lý hoặc ghi giảm theo lý do khác.

ERP phải duy trì nhất quán giữa **tài sản vật lý**, **hồ sơ tài sản**, **sổ tài sản cố định** và **sổ cái kế toán**. Chẳng hạn, phòng IT điều chuyển máy chủ sang địa điểm khác có thể cần thay đổi vị trí và người quản lý; kế toán có thể phải thay đổi bộ phận chịu chi phí khấu hao nhưng không nhất thiết ghi nhận một giao dịch bán tài sản. Ngược lại, bán một máy móc cần tính khấu hao tới thời điểm được quy định, xác định giá trị còn lại, xử lý chứng từ bán và loại tài sản khỏi danh sách đang khấu hao.

Bài học tập trung vào **tài sản cố định hữu hình** và cách thiết kế quy trình trong ERP. Tài sản vô hình, tài sản thuê, bất động sản đầu tư và những trường hợp đặc thù có thể cần phân hệ, phương pháp ghi nhận và quy định riêng. Điều kiện ghi nhận, thời điểm bắt đầu/ngừng khấu hao, giá trị thanh lý ước tính, phương pháp và chế độ kế toán phải được cấu hình theo **chuẩn mực, pháp luật và chính sách kế toán thực sự áp dụng cho doanh nghiệp**; ví dụ số học dưới đây chỉ minh họa cách hệ thống vận hành.

Sau bài học, người học có thể:

- Mô tả được luồng **đề nghị mua → nhận và nghiệm thu → ghi tăng → khấu hao → điều chuyển → thanh lý/ghi giảm**.
- Xác định trách nhiệm và bằng chứng tại các điểm bàn giao giữa mua sắm, quản lý tài sản, bộ phận sử dụng và kế toán.
- Giải thích các trường dữ liệu, sổ khấu hao và bút toán cần đồng bộ trên ERP.
- Tính nguyên giá, khấu hao, hao mòn lũy kế và giá trị còn lại của một ví dụ có điều chuyển và thanh lý.
- Lập kịch bản kiểm thử liên phòng ban, đối soát dữ liệu chuyển đổi và kiểm soát quyền truy cập cho quy trình tài sản.

## 2. Bản đồ vòng đời tài sản và các điểm kiểm soát

```mermaid
flowchart TD
    A[Đề nghị mua sắm hoặc đầu tư] --> B[Phê duyệt ngân sách và đặt mua]
    B --> C[Nhận hàng, lắp đặt, nghiệm thu]
    C --> D{Đủ điều kiện ghi tăng?}
    D -->|Chưa| E[Tập hợp chi phí hoặc xử lý chờ]
    E --> D
    D -->|Đủ| F[Tạo hồ sơ tài sản và xác nhận nguyên giá]
    F --> G[Ghi tăng và đưa vào sử dụng]
    G --> H[Khấu hao và phân bổ chi phí định kỳ]
    H --> I{Sự kiện trong vòng đời}
    I -->|Điều chuyển| J[Đổi vị trí, người giữ hoặc trung tâm chi phí]
    I -->|Nâng cấp hoặc thay đổi ước tính| K[Đánh giá và điều chỉnh theo phê duyệt]
    I -->|Kiểm kê hoặc bảo trì| L[Đối chiếu hiện vật và cập nhật hồ sơ]
    J --> H
    K --> H
    L --> H
    I -->|Hết nhu cầu, hư hỏng hoặc bán| M[Đề nghị thanh lý/ghi giảm]
    M --> N[Phê duyệt và xác định giá trị còn lại]
    N --> O[Thực hiện xử lý tài sản và chứng từ liên quan]
    O --> P[Ghi giảm, dừng khấu hao, đối soát và lưu hồ sơ]
```

Sơ đồ mang tính khái niệm; thứ tự ghi nhận cụ thể, thời điểm ghi tăng và khấu hao phải được kế toán phê duyệt theo chính sách áp dụng. Điểm quan trọng là **mỗi sự kiện nghiệp vụ có đầu vào, người chịu trách nhiệm, điều kiện chuyển trạng thái và dấu vết xác minh**.

| Điểm kiểm soát | Câu hỏi cần trả lời | Bằng chứng điển hình |
| --- | --- | --- |
| Phê duyệt đầu tư/mua | Tài sản có trong nhu cầu và hạn mức được duyệt? | Đề nghị mua, ngân sách, lệnh mua/hợp đồng |
| Nghiệm thu và sẵn sàng sử dụng | Tài sản đã được giao, lắp đặt và đạt điều kiện sử dụng? | Phiếu nhận, nghiệm thu, biên bản bàn giao, ngày sẵn sàng |
| Ghi tăng | Nguyên giá, nhóm tài sản, đơn vị sử dụng và ngày hiệu lực đã được kiểm tra? | Asset master, chứng từ vốn hóa, phê duyệt kế toán |
| Khấu hao | Đúng sổ, phương pháp, thời gian, tài khoản và trung tâm chi phí? | Kết quả chạy khấu hao, nhật ký hạch toán, báo cáo đối soát |
| Điều chuyển | Người nhận, địa điểm, bộ phận chịu chi phí và ngày hiệu lực đã thống nhất? | Phiếu điều chuyển, xác nhận hai bên, lịch sử thay đổi |
| Kiểm kê | Tài sản trong ERP có khớp hiện vật và người quản lý? | Biên bản kiểm kê, ngoại lệ và quyết định xử lý |
| Thanh lý/ghi giảm | Có quyết định hợp lệ, tính đúng giá trị còn lại, dừng tính khấu hao? | Quyết định thanh lý, chứng từ xử lý, bút toán ghi giảm |

## 3. Dữ liệu chủ: mỗi tài sản phải có hồ sơ có thể truy vết

### 3.1. Những trường thông tin tối thiểu

| Nhóm | Trường thông tin ví dụ | Lý do cần thiết |
| --- | --- | --- |
| **Định danh** | Mã tài sản duy nhất, tên, nhóm, mã tài sản cha/thành phần, serial | Tránh ghi trùng và liên kết tài sản vật lý với chứng từ |
| **Nguồn hình thành** | PO/hợp đồng, phiếu nhận, hóa đơn, dự án đầu tư, ngày nghiệm thu | Truy ngược nguyên giá và quyết định vốn hóa |
| **Sở hữu và quản lý** | Pháp nhân, đơn vị, bộ phận, người quản lý, địa điểm, trạng thái sử dụng | Kiểm kê, quản trị hiện vật và phân bổ trách nhiệm |
| **Giá trị** | Nguyên giá, đồng tiền, ngày ghi tăng, ngày sẵn sàng sử dụng, giá trị còn lại | Ghi nhận và đối soát sổ tài sản |
| **Khấu hao** | Sổ khấu hao, phương pháp, thời gian hữu ích, giá trị thanh lý ước tính nếu áp dụng, ngày hiệu lực, lịch sử điều chỉnh | Tính toán nhất quán và giải thích số liệu |
| **Kế toán** | Nhóm tài khoản tài sản, hao mòn lũy kế, chi phí khấu hao, trung tâm chi phí, quy tắc phân bổ | Sinh bút toán đúng mục đích |
| **Vòng đời và kiểm soát** | Trạng thái, lịch sử điều chuyển, kiểm kê, sửa chữa/nâng cấp, quyết định ghi giảm, người phê duyệt | Truy vết thay đổi và quản trị tuân thủ |

**Mã tài sản** nên ổn định xuyên suốt vòng đời. Khi di chuyển giữa hai phòng trong cùng pháp nhân, không nên tự tạo một tài sản mới chỉ vì người quản lý hoặc địa điểm thay đổi. Nếu cần tách tài sản theo thành phần có thời gian hữu ích khác nhau, phải có quyết định ghi nhận và quy tắc liên kết rõ ràng.

### 3.2. Trạng thái là dữ liệu điều khiển nghiệp vụ

ERP thường cần phân biệt các trạng thái như: **đang đề nghị**, **đang mua**, **đang lắp đặt/chờ vốn hóa**, **đã ghi tăng**, **đang sử dụng**, **tạm ngừng theo chính sách**, **chờ thanh lý**, **đã ghi giảm**. Không nhất thiết sản phẩm ERP nào cũng có đúng các tên trạng thái này; nhóm triển khai phải ánh xạ sang cơ chế sản phẩm thực tế.

Hệ thống cần kiểm soát những chuyển đổi bất hợp lý. Ví dụ:

- Không tính khấu hao cho hồ sơ chưa được ghi nhận đủ điều kiện theo chính sách.
- Không cho ghi giảm hoàn tất khi thiếu quyết định phê duyệt bắt buộc.
- Không tính khấu hao kỳ tiếp theo cho tài sản đã được ghi giảm hợp lệ.
- Không ghi trùng vốn hóa nếu cùng một chứng từ nguồn đã tạo tài sản.
- Khi điều chuyển, giữ được **lịch sử trước và sau thay đổi** cùng ngày hiệu lực.

### 3.3. Phân biệt hiện vật và tài sản kế toán

Một bộ máy có thể gồm nhiều bộ phận nhưng được quản lý như **một tài sản kế toán** hoặc nhiều thành phần theo chính sách ghi nhận. Ngược lại, một hóa đơn có thể mua 20 laptop, được tạo thành 20 tài sản vật lý có mã riêng. Cần xác định nguyên tắc tách/gộp khi thiết kế mapping từ danh mục mua hàng sang asset master; tránh mặc định quan hệ “một hóa đơn = một tài sản”.

## 4. Từ mua sắm và nghiệm thu đến ghi tăng

### 4.1. Các nguồn phát sinh tài sản

Tài sản có thể hình thành từ:

1. **Mua sắm thông thường:** yêu cầu mua → phê duyệt → PO → nhận hàng → hóa đơn → ghi tăng.
2. **Đầu tư, xây dựng hoặc lắp đặt:** chi phí được tập hợp theo công trình/dự án, sau đó chuyển thành tài sản khi đủ điều kiện.
3. **Tự xây dựng hoặc chế tạo:** tập hợp vật tư, nhân công và các khoản đủ điều kiện theo chính sách.
4. **Nhận điều chuyển giữa pháp nhân, góp vốn hoặc hình thức tiếp nhận khác:** cần xử lý nguồn gốc, định giá và chứng từ tương ứng theo chính sách và quy định áp dụng.
5. **Ghi nhận bổ sung do kiểm kê hoặc chỉnh sai sót:** phải qua kiểm tra nguồn gốc và thẩm quyền phê duyệt, không tạo tài sản bằng một thao tác thủ công thiếu căn cứ.

Trong mọi trường hợp, **chứng từ nguồn** và **thời điểm đủ điều kiện ghi nhận** cần độc lập với thời điểm người dùng nhập liệu.

### 4.2. Phân biệt hàng đã nhận, tài sản đủ điều kiện và chi phí phải vốn hóa

Nhận một chiếc máy mới **không nhất thiết đồng nghĩa** có thể lập tức tính khấu hao. Máy có thể còn chờ lắp đặt, chạy thử hoặc nghiệm thu. ERP cần thể hiện trạng thái chờ phù hợp, đồng thời tập hợp các khoản chi liên quan được phép cấu thành nguyên giá.

Ví dụ minh họa, doanh nghiệp mua máy đóng gói:

| Khoản mục | Giá trị giả định | Xử lý để xác định nguyên giá |
| --- | ---: | --- |
| Giá mua máy (không xét các loại thuế trong ví dụ) | 240.000.000 đồng | Được xem xét ghi nhận theo hóa đơn và điều kiện kế toán |
| Chi phí lắp đặt trực tiếp để máy sẵn sàng sử dụng | 12.000.000 đồng | Giả định đủ điều kiện cấu thành nguyên giá |
| Đào tạo vận hành sau khi máy đã sẵn sàng | 3.000.000 đồng | Giả định là chi phí kỳ, không nằm trong nguyên giá ở ví dụ |
| **Nguyên giá được duyệt trong ví dụ** | **252.000.000 đồng** | **240.000.000 + 12.000.000** |

Khoản nào được tính vào nguyên giá **không thể quyết định chỉ bằng tên chi phí**. Kế toán phải đánh giá bản chất, thời điểm phát sinh, chứng từ, chế độ kế toán và chính sách hiện hành. Thuế GTGT, chiết khấu, chênh lệch tỷ giá hoặc các khoản thuế/phí khác có thể ảnh hưởng giá ghi nhận tùy trường hợp; ví dụ bỏ qua để tập trung vào quy trình ERP.

### 4.3. Điểm bàn giao giữa các bộ phận

| Bước | Người thực hiện/chịu trách nhiệm | Hệ thống hoặc chứng từ | Điều kiện hoàn thành |
| --- | --- | --- | --- |
| Phê duyệt nhu cầu | Chủ ngân sách/quản lý có thẩm quyền | Đề nghị mua và hạn mức | Nhu cầu được chấp thuận |
| Mua và nhận | Mua hàng, kho hoặc bộ phận nhận | PO, phiếu nhận, biên bản kiểm tra | Đối chiếu số lượng, hàng và nhà cung cấp |
| Lắp đặt/nghiệm thu | Kỹ thuật, bộ phận sử dụng | Biên bản lắp đặt, nghiệm thu | Xác nhận khả năng đưa vào sử dụng |
| Tập hợp và kiểm tra chi phí | Kế toán/AP, người phụ trách dự án | Hóa đơn, chi phí liên quan, mã dự án | Chi phí được phân loại, đối chiếu và được duyệt |
| Tạo hồ sơ, ghi tăng | Quản trị tài sản và kế toán tài sản | Asset master, chứng từ ghi tăng | Đúng nguyên giá, ngày hiệu lực, nhóm và sổ khấu hao |
| Bàn giao hiện vật | Bộ phận sử dụng/quản lý tài sản | Mã tài sản, người giữ, vị trí | Người nhận và người giao xác nhận |

## 5. Thiết lập khấu hao và ghi nhận chi phí định kỳ

### 5.1. Cấu hình quan trọng

Khi ghi tăng, cần xác nhận **ngày bắt đầu khấu hao theo chính sách**, nguyên giá được trích khấu hao, thời gian hữu ích, phương pháp, giá trị thanh lý ước tính nếu áp dụng, tài khoản và trung tâm chi phí. Một số ERP quản lý **nhiều sổ khấu hao (*depreciation books*)** để phục vụ báo cáo kế toán và yêu cầu quản trị/thuế; các sổ có thể khác phương pháp hoặc thời gian hữu ích. Sự khác biệt phải được kiểm soát theo mục đích và nguyên tắc báo cáo, không tùy ý thay đổi để đạt một số lợi nhuận mong muốn.

Các phương pháp có thể bao gồm đường thẳng, số dư giảm dần hoặc theo sản lượng, tùy chuẩn mực, quy định và thiết kế giải pháp. Bài này dùng **đường thẳng** để minh họa phép tính.

### 5.2. Ví dụ tính khấu hao đường thẳng

Tiếp tục với máy đóng gói có:

- Nguyên giá: **252.000.000 đồng**.
- Giá trị thanh lý ước tính cuối thời gian sử dụng: **12.000.000 đồng**.
- Thời gian hữu ích theo chính sách được duyệt trong ví dụ: **5 năm = 60 tháng**.
- Giả định đủ điều kiện bắt đầu khấu hao **ngày 01/01/2026**, toàn bộ tháng 01 được tính khấu hao; không có điều chỉnh ước tính trong thời gian nêu dưới đây.

```text
Giá trị tính khấu hao     = 252.000.000 - 12.000.000 = 240.000.000 đồng
Khấu hao năm (đường thẳng)= 240.000.000 / 5 = 48.000.000 đồng/năm
Khấu hao tháng            = 240.000.000 / 60 = 4.000.000 đồng/tháng
```

Bút toán **minh họa về bản chất** trong một kỳ: ghi **Nợ chi phí khấu hao** (theo bộ phận sử dụng/tài khoản phù hợp) và **Có hao mòn lũy kế** số tiền 4.000.000 đồng. Mã tài khoản cụ thể phụ thuộc hệ thống tài khoản và chế độ kế toán doanh nghiệp áp dụng.

| Mốc | Khấu hao kỳ | Hao mòn lũy kế | Giá trị còn lại |
| --- | ---: | ---: | ---: |
| Ngay sau khi ghi tăng 01/01/2026 | 0 | 0 | 252.000.000 |
| Hết 31/01/2026 | 4.000.000 | 4.000.000 | 248.000.000 |
| Hết 30/06/2026 | 4.000.000 trong tháng 6 | 24.000.000 | 228.000.000 |
| Hết 31/12/2026 | 4.000.000 trong tháng 12 | 48.000.000 | 204.000.000 |

Công thức kiểm tra cơ bản:

```text
Giá trị còn lại = Nguyên giá - Hao mòn lũy kế - Giảm giá trị được ghi nhận (nếu có)
```

Trong ví dụ này **không có khoản giảm giá trị riêng**, nên cuối năm 2026: `252.000.000 - 48.000.000 = 204.000.000 đồng`.

**Chú ý:** cơ chế ngày ghi tăng và tính khấu hao theo tháng, ngày hoặc quy ước khác có thể làm thay đổi kết quả trong tháng đầu/cuối. Cần kiểm thử chính xác quy tắc được phê duyệt cho sổ khấu hao trên ERP; không áp công thức 4.000.000 đồng/tháng cho mọi tài sản bất kể ngày sử dụng hoặc phương pháp.

### 5.3. Quy trình chạy khấu hao và đóng kỳ

1. Kế toán kiểm tra danh sách tài sản ghi tăng, điều chuyển, ghi giảm và điều chỉnh trong kỳ.
2. ERP tính **khấu hao dự kiến** theo từng tài sản/sổ và xác định trung tâm chi phí có hiệu lực.
3. Người có trách nhiệm đối chiếu tổng, kiểm tra ngoại lệ: nguyên giá âm, tài sản thiếu phương pháp, ngày không hợp lệ, lũy kế vượt mức cho phép hoặc tài sản đã ghi giảm còn được tính.
4. Kế toán xác nhận và **ghi sổ khấu hao**, chuyển bút toán sang sổ cái theo cấu hình.
5. Đối chiếu sổ tài sản với tài khoản nguyên giá, hao mòn lũy kế và chi phí khấu hao trên sổ cái.
6. Khóa kỳ theo thẩm quyền, lưu nhật ký tính toán và bằng chứng phê duyệt để tránh chạy trùng.

Một hệ thống đáng tin cậy phải cho phép giải thích **khấu hao của một tài sản trong một kỳ bằng các tham số và sự kiện lịch sử**. Nếu chỉ có con số tổng nhưng không truy được từng tài sản hoặc ngày hiệu lực thay đổi, việc điều tra sai lệch cuối kỳ sẽ khó khăn.

## 6. Điều chuyển tài sản: khác nhau giữa vị trí, chi phí và sở hữu

“Điều chuyển tài sản” có nhiều bản chất. Cần xác định đúng vì một thay đổi địa điểm không tương đương giao dịch chuyển quyền sở hữu.

| Loại điều chuyển | Nội dung thay đổi | Hệ quả thường gặp |
| --- | --- | --- |
| **Đổi địa điểm** | Kho, nhà máy, phòng, vị trí hoặc người giữ | Cập nhật asset master, xác nhận hiện vật, kiểm kê |
| **Đổi bộ phận sử dụng** | Phòng ban, trung tâm chi phí, đơn vị chịu khấu hao | Cập nhật phân bổ chi phí theo ngày hiệu lực và chính sách |
| **Điều chuyển trong cùng pháp nhân** | Có thể đổi cả địa điểm và cost center nhưng vẫn cùng chủ sở hữu kế toán | Thông thường không tạo doanh thu hoặc ghi giảm chỉ vì đổi bộ phận; cần kiểm tra chính sách và cấu hình |
| **Điều chuyển giữa pháp nhân** | Chủ thể sở hữu kế toán thay đổi | Có thể cần giao dịch liên công ty, ghi giảm/ghi tăng, định giá và xử lý thuế theo quy định áp dụng |
| **Cho mượn, thuê hoặc giao bên khác sử dụng** | Người khai thác khác người sở hữu | Phải xem xét hợp đồng, quyền sử dụng, kiểm kê và cách ghi nhận đặc thù |

### 6.1. Quy trình điều chuyển trong cùng pháp nhân

1. Bộ phận gửi **đề nghị điều chuyển**, nêu mã tài sản, tình trạng, địa điểm và người nhận dự kiến.
2. Chủ sở hữu/quản lý được ủy quyền phê duyệt theo hạn mức và quy định.
3. Người giao và người nhận xác nhận **tài sản vật lý**, serial/phụ kiện và ngày bàn giao.
4. ERP cập nhật **vị trí, người giữ, bộ phận, trung tâm chi phí và ngày hiệu lực**; giữ lịch sử thay đổi.
5. Nếu trung tâm chi phí thay đổi, kế toán xác minh quy tắc phân bổ khấu hao từ kỳ áp dụng.
6. Bộ phận quản lý tài sản đối chiếu sổ với biên bản, kế hoạch kiểm kê và hồ sơ bảo trì.

Không nên sửa trực tiếp thông tin hiện tại rồi làm mất dữ liệu về vị trí hoặc người giữ trong quá khứ. Lịch sử điều chuyển phải trả lời được: *ai sở hữu hiện vật, sử dụng ở đâu, có hiệu lực khi nào, ai duyệt và khấu hao đã phân bổ về bộ phận nào?*

### 6.2. Ví dụ điều chuyển ảnh hưởng phân bổ khấu hao

Giả sử máy đóng gói tại mục 5 ban đầu thuộc **Trung tâm chi phí A**, được bàn giao sang **Trung tâm chi phí B** có hiệu lực **01/07/2026**. Kế toán phê duyệt rằng tháng 01–06 phân bổ cho A và tháng 07–12 phân bổ cho B, không phát sinh đánh giá lại nguyên giá.

| Khoảng thời gian | Bộ phận chịu chi phí | Số tháng | Khấu hao |
| --- | --- | ---: | ---: |
| 01/01–30/06/2026 | A | 6 | 24.000.000 |
| 01/07–31/12/2026 | B | 6 | 24.000.000 |
| **Cả năm 2026** | **A + B** | **12** | **48.000.000** |

**Kết quả:** nguyên giá vẫn **252.000.000 đồng**, hao mòn lũy kế cuối năm vẫn **48.000.000 đồng**, giá trị còn lại vẫn **204.000.000 đồng**. Điều chuyển chỉ thay đổi **nơi phân bổ chi phí và thông tin quản lý hiện vật** trong ví dụ. Nếu ERP không hỗ trợ thay đổi cost center có hiệu lực theo ngày, phải thiết kế cách xử lý được kế toán chấp thuận và kiểm thử tránh ghi lại khấu hao của các kỳ trước.

## 7. Các sự kiện trong thời gian sử dụng: sửa chữa, nâng cấp, điều chỉnh

Ngoài khấu hao và điều chuyển, tài sản có thể phát sinh nhiều thay đổi cần được quản lý bằng quy tắc rõ ràng.

| Sự kiện | Câu hỏi nghiệp vụ | Hệ quả cần đánh giá |
| --- | --- | --- |
| **Bảo dưỡng/sửa chữa thường xuyên** | Khoản chi chỉ duy trì hoạt động hiện có hay tạo lợi ích vượt mức được xác nhận? | Xử lý chi phí hoặc vốn hóa theo chính sách được duyệt |
| **Nâng cấp, cải tạo** | Công việc có đủ điều kiện tăng giá trị ghi sổ, làm đổi thời gian hữu ích hoặc thành phần tài sản không? | Xem vốn hóa bổ sung, thay đổi lịch khấu hao cho kỳ còn lại |
| **Thay đổi ước tính** | Thời gian hữu ích, giá trị thanh lý hoặc cách sử dụng có đổi? | Điều chỉnh theo chuẩn mực và thời điểm áp dụng, lưu lý do/phê duyệt |
| **Hư hỏng/mất mát** | Hiện vật còn sử dụng và có tổn thất cần ghi nhận không? | Kiểm kê, đánh giá giảm giá trị/ghi giảm và xử lý trách nhiệm |
| **Tách/gộp thành phần** | Có cần quản lý bộ phận với vòng đời riêng không? | Chia tài sản, chuyển nguyên giá/hao mòn theo phương pháp được duyệt |
| **Đánh giá lại hoặc giảm giá trị** | Quy định và chính sách có yêu cầu/cho phép không? | Xử lý bằng chức năng và sổ phù hợp, đối soát với sổ cái |
| **Tài sản khấu hao hết nhưng còn dùng** | Tài sản có còn hiện vật và tạo lợi ích? | Tiếp tục quản lý hiện vật/kiểm kê; không tự xóa vì giá trị đã hết khấu hao |

**Không mặc định** tất cả chi phí sửa chữa được cộng vào nguyên giá, cũng không mặc định nâng cấp luôn được ghi chi phí kỳ. Việc phân loại thuộc trách nhiệm của kế toán và chủ nghiệp vụ được phân quyền. ERP nên yêu cầu hồ sơ/biên bản và giữ dấu vết của thay đổi nguyên giá, thời gian hữu ích hoặc phương pháp.

### 7.1. Kiểm soát thay đổi lịch khấu hao

Một thay đổi ước tính có thể tác động nhiều kỳ và tài khoản. Quy trình tối thiểu gồm:

- Ghi đề nghị và căn cứ kỹ thuật/kinh tế, ngày hiệu lực.
- Kế toán kiểm tra chính sách và xác định cách xử lý kỳ tương lai hay kỳ quá khứ theo quy định áp dụng.
- Chạy **mô phỏng trước khi ghi sổ** và so sánh lịch cũ với lịch mới.
- Phê duyệt, lưu phiên bản và nhật ký thay đổi.
- Đối chiếu kết quả sau khi hệ thống cập nhật; kiểm thử tình huống làm tròn và ngày biên.

Không cho phép người dùng đổi trực tiếp nguyên giá hay hao mòn lũy kế để làm khớp số tổng mà không có giao dịch điều chỉnh hợp lệ.

## 8. Thanh lý, bán hoặc ghi giảm tài sản

### 8.1. Các hình thức ghi giảm

Tài sản có thể được **bán**, **thanh lý phế liệu**, **hủy bỏ**, **mất mát** hoặc chuyển quyền sở hữu theo các phương án hợp lệ. Mỗi loại có hồ sơ và xử lý kế toán/thuế khác nhau. Không nên thiết kế một nút “xóa tài sản” cho mọi trường hợp.

Quy trình kiểm soát có thể tổ chức như sau:

1. **Đề nghị ghi giảm:** bộ phận sử dụng nêu mã tài sản, tình trạng, lý do, hình thức xử lý, người quản lý hiện tại.
2. **Kiểm tra hiện vật và quyền sở hữu:** đối chiếu asset master, số serial, tài sản đang bảo đảm/nghĩa vụ liên quan nếu có.
3. **Phê duyệt phương án xử lý:** cấp có thẩm quyền quyết định bán, hủy hoặc điều chuyển hợp lệ; xác định người thực hiện và chứng từ cần có.
4. **Tính đến ngày ghi giảm:** kế toán xác định nguyên giá, hao mòn lũy kế, khoản giảm giá trị (nếu có), **giá trị còn lại** và khấu hao kỳ cuối theo chính sách.
5. **Thực hiện giao dịch và ghi nhận:** xuất tài sản về mặt hiện vật, lập hóa đơn/chứng từ khi cần, ghi nhận khoản thu, chi phí xử lý và bút toán ghi giảm.
6. **Đối soát và khóa hồ sơ:** đảm bảo tài sản không tiếp tục khấu hao, số dư sổ tài sản bằng số dư sổ cái, có biên bản và dấu vết phê duyệt.

### 8.2. Tính giá trị còn lại và kết quả thanh lý

Tiếp tục ví dụ máy đóng gói: sau 12 tháng năm 2026, doanh nghiệp tiếp tục trích khấu hao **3 tháng từ 01/01 đến 31/03/2027**, rồi bán tài sản **ngày 31/03/2027**, giả định được tính đầy đủ khấu hao đến hết tháng 3 theo chính sách ví dụ.

```text
Nguyên giá                                         252.000.000
Hao mòn lũy kế đến 31/12/2026                      48.000.000
Khấu hao 01/01–31/03/2027 = 3 × 4.000.000          12.000.000
Hao mòn lũy kế khi ghi giảm                         60.000.000
Giá trị còn lại = 252.000.000 − 60.000.000         192.000.000
```

Giả định doanh nghiệp bán với **giá bán trước các khoản thuế liên quan là 210.000.000 đồng**, chi phí xử lý/bán là **5.000.000 đồng**, và không có tổn thất hoặc khoản điều chỉnh khác.

```text
Tiền thu từ bán (trước thuế liên quan)              210.000.000
Chi phí liên quan đến bán                            5.000.000
Giá trị còn lại được ghi giảm                      192.000.000
Kết quả ròng minh họa = 210.000.000 − 5.000.000
                        − 192.000.000               13.000.000 đồng (lãi)
```

Cách **trình bày doanh thu, chi phí và lãi/lỗ** trên tài khoản hoặc báo cáo phụ thuộc chế độ kế toán áp dụng; có thể ghi nhận khoản thu và các khoản chi phí/giá trị còn lại riêng rồi xác định kết quả. Ví dụ cố ý không dùng số hiệu tài khoản và không tính thuế để tránh đồng nhất số học minh họa với bút toán bắt buộc của mọi doanh nghiệp.

### 8.3. Những kiểm tra bắt buộc khi ghi giảm

- Tài sản có đang gắn với người dùng, địa điểm hoặc đơn vị cần thu hồi trước khi xử lý không?
- Người đề xuất và người phê duyệt có đúng thẩm quyền, có cần đấu giá/định giá hay thủ tục khác không?
- Bút toán khấu hao kỳ cuối đã được tính đúng, có nguy cơ trích hai lần không?
- Nguyên giá và hao mòn lũy kế đã được loại khỏi sổ tương ứng, khoản thu và chi phí có chứng từ?
- Trạng thái asset master đã thành **đã ghi giảm** và không còn phát sinh khấu hao kỳ kế tiếp?
- Chứng từ trên AP/AR/GL và báo cáo quản lý tài sản đã đối soát?
- Biên bản, hóa đơn và lịch sử hệ thống đã được lưu theo chính sách?

Một tài sản **khấu hao hết** không đồng nghĩa phải thanh lý ngay. Nếu hiện vật còn sử dụng, cần giữ bản ghi quản lý và kiểm kê đến khi có quyết định ghi giảm hợp lệ.

## 9. Tình huống xuyên suốt: một tài sản qua ba giai đoạn

Bảng dưới nối các phép tính trước đó thành câu chuyện duy nhất. *Toàn bộ dữ liệu là giả định để học, trong một sổ khấu hao, phương pháp đường thẳng và không có giảm giá trị hoặc thay đổi ước tính.*

| Thời điểm | Sự kiện | Nguyên giá | Hao mòn lũy kế | Giá trị còn lại | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| 01/01/2026 | Đủ điều kiện ghi tăng, đưa vào sử dụng tại A | 252.000.000 | 0 | 252.000.000 | Thời gian 60 tháng, giá trị thanh lý ước tính 12.000.000 |
| 30/06/2026 | Sau 6 tháng khấu hao | 252.000.000 | 24.000.000 | 228.000.000 | Sáu tháng đầu chi phí thuộc A |
| 01/07/2026 | Điều chuyển sang B | 252.000.000 | 24.000.000 | 228.000.000 | Đổi bộ phận và trung tâm chi phí, không tạo ghi giảm |
| 31/12/2026 | Hoàn tất khấu hao năm | 252.000.000 | 48.000.000 | 204.000.000 | A chịu 24 triệu, B chịu 24 triệu |
| 31/03/2027 | Trích đủ 3 tháng đầu 2027 rồi bán | 252.000.000 | 60.000.000 | 192.000.000 | Giá bán 210 triệu, chi phí bán 5 triệu |
| Sau ghi giảm | Đã thanh lý khỏi sổ tài sản | 0 trên tài sản đang ghi nhận | 0 trên tài sản đang ghi nhận | 0 | Giữ hồ sơ giao dịch lịch sử; lãi ròng 13 triệu theo giả định |

Hai con số quan trọng cần đối chiếu:

- **Chi phí khấu hao cả năm 2026:** `6 × 4 triệu + 6 × 4 triệu = 48 triệu`. Điều chuyển giữa hai trung tâm chi phí **không làm tăng tổng khấu hao**.
- **Giá trị còn lại khi bán:** `252 − (48 + 12) = 192 triệu`; **kết quả ròng minh họa** `210 − 5 − 192 = 13 triệu`.

Không được cộng 12 triệu “giá trị thanh lý ước tính” của **công thức khấu hao** vào 210 triệu **giá bán thực tế**. Một giá trị là giả định trong thời gian hữu ích để tính khấu hao, còn giá bán là khoản thu của giao dịch cụ thể.

## 10. Tích hợp quy trình tài sản với các phân hệ ERP

Quản lý tài sản là quy trình **xuyên suốt**, vì các sự kiện phát sinh ở nhiều phân hệ.

| Nguồn/đích | Dữ liệu và sự kiện | Kiểm soát tích hợp |
| --- | --- | --- |
| **Mua hàng (Procurement)** | Yêu cầu mua, PO, nhà cung cấp, phân loại tài sản | Mã chứng từ nguồn, phê duyệt ngân sách, tránh tạo tài sản trùng |
| **Kho/nhận hàng** | Ngày nhận, số lượng, serial, tình trạng, nơi nhận | Trường hợp nhận nhiều lần, trả hàng và chênh lệch số lượng |
| **Công nợ phải trả (AP)** | Hóa đơn, giá mua, chi phí trực tiếp, thuế/phí liên quan | Đối chiếu hóa đơn – PO – nhận hàng, vốn hóa đúng thành phần |
| **Dự án/CIP** | Chi phí lắp đặt, xây dựng, nghiệm thu công trình | Kết chuyển đúng thời điểm và đúng số tiền sang tài sản |
| **Tài sản cố định (FA)** | Asset master, nguyên giá, khấu hao, điều chuyển, ghi giảm | Lịch sử giao dịch và sổ khấu hao nhất quán |
| **Sổ cái (GL)** | Tài khoản nguyên giá, hao mòn, chi phí khấu hao, điều chỉnh, ghi giảm | Đối soát từng nhóm tài sản và kỳ báo cáo |
| **Trung tâm chi phí/HR/tổ chức** | Bộ phận sử dụng, người giữ, địa điểm, cơ cấu tổ chức | Giá trị hiệu lực theo ngày; không mất lịch sử khi đổi cơ cấu |
| **Bảo trì/kiểm kê/CMMS** | Tình trạng, lịch sửa chữa, quét mã, yêu cầu bảo trì | Cùng mã tài sản; phân biệt sửa chữa với nâng cấp vốn hóa |
| **Bán hàng/AR/thu tiền khi thanh lý** | Chứng từ bán, khoản phải thu, thanh toán | Thu tiền, thuế và ghi giảm được đối chiếu đầy đủ |

### 10.1. Khóa liên kết và nguyên tắc không ghi trùng

Ví dụ, cùng một máy có thể gắn với PO, một hoặc nhiều phiếu nhận, hóa đơn, mã dự án lắp đặt và cuối cùng là một mã tài sản. Khi tích hợp, phải thống nhất quan hệ **một–nhiều** và quy tắc ghi nhận mỗi nguồn chỉ một lần. Nếu API được gửi lại sau lỗi mạng, hệ thống cần cơ chế **không nhân đôi giao dịch** (*idempotency*) hoặc đối chiếu khóa tham chiếu để phát hiện trùng.

Một chứng từ PO đã gửi không có nghĩa tài sản đã đủ điều kiện ghi tăng; một phiếu nhận không tự xác minh toàn bộ chi phí được vốn hóa; và một lệnh điều chuyển hiện vật không tự động là chuyển quyền sở hữu giữa pháp nhân.

### 10.2. Phân tách sự kiện và dữ liệu chủ

Vị trí và trung tâm chi phí là dữ liệu có thể đổi theo thời gian. Báo cáo khấu hao tháng 5 phải cho thấy **thông tin hiệu lực trong tháng 5**, dù đến tháng 9 tài sản đã sang bộ phận khác. ERP hoặc hệ thống báo cáo cần lưu lịch sử giao dịch và thời điểm hiệu lực để dựng lại bức tranh của kỳ cũ.

## 11. Phân quyền, phê duyệt và kiểm soát nội bộ

Rủi ro của quy trình tài sản bao gồm ghi tăng không có tài sản thật, vốn hóa sai chi phí, tự điều chỉnh thời gian khấu hao để thay đổi lợi nhuận, điều chuyển không cập nhật người giữ và ghi giảm thiếu phê duyệt. Vì vậy thiết kế ERP cần phân tách nhiệm vụ (*segregation of duties – SoD*) ở những điểm quan trọng.

### 11.1. Ma trận trách nhiệm minh họa

| Hoạt động | Người thực hiện | Người phê duyệt/chấp nhận theo thẩm quyền | Bộ phận tham vấn/kiểm soát |
| --- | --- | --- | --- |
| Đề nghị mua tài sản | Bộ phận sử dụng/mua sắm | Chủ ngân sách | Kế toán, mua hàng |
| Nghiệm thu và bàn giao | Kỹ thuật/bộ phận sử dụng | Quản lý nghiệm thu được ủy quyền | Kho, dự án, quản lý tài sản |
| Xác định nguyên giá và ghi tăng | Kế toán tài sản | Kế toán trưởng hoặc người được ủy quyền | AP, chủ dự án, quản lý tài sản |
| Thay đổi phương pháp/thời gian hữu ích | Kế toán tài sản lập đề nghị | Người có thẩm quyền về chính sách kế toán | Bộ phận sử dụng, kiểm soát nội bộ |
| Đề nghị và thực hiện điều chuyển | Người quản lý hiện vật | Cấp quản lý được ủy quyền; người giao/nhận xác nhận | Kế toán nếu đổi phân bổ |
| Chạy và ghi sổ khấu hao | Kế toán tài sản | Người rà soát/duyệt theo quy chế đóng kỳ | Kế toán tổng hợp |
| Thanh lý hoặc bán | Bộ phận sử dụng/quản lý tài sản | Cấp có thẩm quyền quyết định thanh lý | Kế toán, pháp chế/mua bán khi cần |
| Đối soát FA–GL và kiểm kê | Kế toán tổng hợp/quản lý tài sản | Người phê duyệt kết quả đối soát | Kiểm soát nội bộ, đơn vị sử dụng |

Bảng này chỉ là **gợi ý để xây RACI**. Trong dự án thật, cần gắn chức danh, quyền truy cập và cấp phê duyệt với tổ chức, chính sách và chế độ kế toán áp dụng.

### 11.2. Các kiểm soát ERP nên có

- **Đặc quyền tối thiểu:** người quản lý hiện vật có thể đề nghị điều chuyển nhưng không mặc nhiên sửa nguyên giá hoặc bút toán.
- **Tách người nhập và người duyệt:** nhất là khi ghi tăng thủ công, điều chỉnh khấu hao hoặc thanh lý có ảnh hưởng tài chính.
- **Kiểm soát trường quan trọng:** nguyên giá, phương pháp, thời gian hữu ích, ngày ghi tăng và ngày ghi giảm cần phê duyệt/lưu vết khi sửa.
- **Khóa kỳ kế toán:** không cho thay đổi hồi tố không được phép; các bút toán điều chỉnh có quy trình hợp lệ.
- **Giữ nhật ký thao tác:** ai tạo/sửa/duyệt, trước–sau, thời điểm, lý do, chứng từ tham chiếu.
- **Đối soát độc lập:** số dư nguyên giá, hao mòn và chi phí trên FA khớp GL theo kỳ, tài sản và nhóm.
- **Kiểm kê hiện vật:** đối chiếu mã/serial/người giữ/địa điểm, có biên bản giải quyết sai lệch.

Không nên chọn cấu hình thuận tiện nhưng bỏ đi kiểm soát quan trọng. Nếu một doanh nghiệp nhỏ phải kiêm nhiệm vai trò, cần có kiểm tra bù đắp phù hợp, ví dụ phê duyệt từ cấp khác hoặc rà soát độc lập định kỳ.

## 12. Di chuyển dữ liệu tài sản khi triển khai ERP

Di chuyển tài sản từ hệ thống cũ không chỉ là chép mã và nguyên giá. Doanh nghiệp phải bảo toàn **giá trị kế toán, hồ sơ hiện vật và lịch sử có ý nghĩa** tại ngày chuyển đổi (*cutover date*).

### 12.1. Dữ liệu cần chuẩn bị

| Nhóm dữ liệu | Ví dụ trường cần đối chiếu |
| --- | --- |
| Danh mục tài sản đang theo dõi | Mã cũ, mã mới, tên, nhóm, serial, địa điểm, người giữ, pháp nhân |
| Giá trị tại ngày chuyển đổi | Nguyên giá, hao mòn lũy kế, giảm giá trị nếu có, giá trị còn lại, đồng tiền |
| Cấu hình khấu hao | Sổ khấu hao, phương pháp, thời gian hữu ích ban đầu/còn lại, ngày có hiệu lực, giá trị thanh lý nếu áp dụng |
| Cơ cấu phân bổ | Trung tâm chi phí hiện tại, lịch sử thay đổi cần thiết, tài khoản hạch toán |
| Nguồn hình thành và trạng thái | Chứng từ nguồn, ngày ghi tăng, tài sản đang lắp đặt, đã dùng, chờ thanh lý hoặc đã ghi giảm |
| Tài sản đặc thù | Tài sản thành phần, tài sản khấu hao hết còn dùng, cải tạo, tách/gộp, thay đổi ước tính |

### 12.2. Ví dụ số dư đầu kỳ chuyển đổi

Giả sử go-live ERP mới **01/01/2027**, chọn số liệu kết thúc **31/12/2026** làm số dư mở đầu; máy đóng gói trong tình huống có:

```text
Nguyên giá                  252.000.000
Hao mòn lũy kế               48.000.000
Giảm giá trị khác                     0
Giá trị còn lại             204.000.000
Bộ phận chịu khấu hao        B
Thời gian đã trích           12 tháng (theo giả định)
Khấu hao dự kiến tháng 1      4.000.000
```

ERP mới phải tiếp tục từ **số dư đã được đối soát**, không bắt đầu lại khấu hao từ nguyên giá như tài sản mới. Nếu hệ thống cũ đã hạch toán khấu hao tháng 01/2027 trước khi chuyển dữ liệu, phương án cutover phải xử lý để **không ghi trùng** kỳ đó.

Không suy ngược thời gian hữu ích chỉ từ giá trị còn lại nếu hồ sơ có thay đổi ước tính, giảm giá trị hay các quy tắc tính khác. Những trường hợp này phải được xem xét riêng khi mapping.

### 12.3. Đối soát theo nhiều lớp

1. **Số lượng hồ sơ:** số tài sản theo từng trạng thái, nhóm và pháp nhân.
2. **Danh tính và quản lý hiện vật:** mã, serial, địa điểm, người giữ và tài sản khấu hao hết còn sử dụng.
3. **Giá trị:** tổng nguyên giá, hao mòn lũy kế, giảm giá trị (nếu có), giá trị còn lại theo pháp nhân/nhóm/sổ.
4. **Liên kết FA–GL:** các tài khoản liên quan khớp sau khi phân loại chênh lệch hợp lệ.
5. **Kết quả khấu hao tiếp theo:** chạy mô phỏng kỳ đầu trên ERP mới và so với lịch đã phê duyệt, giải thích sai khác do quy tắc hoặc làm tròn.
6. **Các hồ sơ đặc biệt:** đang lắp đặt, nâng cấp dở, điều chuyển chờ duyệt, chờ thanh lý, tài sản đã ghi giảm.

Mọi sai lệch phải có người xử lý, căn cứ quyết định và dấu vết phê duyệt. Không “ép” tổng số khớp bằng một bút toán điều chỉnh chung khi chưa hiểu sai lệch thuộc tài sản nào và nguyên nhân gì.

## 13. Thiết kế kiểm thử SIT/UAT theo vòng đời tài sản

### 13.1. Phân biệt SIT và UAT

**SIT (System Integration Testing)** kiểm tra kết nối giữa mua hàng/AP, quản lý tài sản, sổ cái, trung tâm chi phí và các ứng dụng khác. **UAT (User Acceptance Testing)** để người dùng nghiệp vụ xác minh rằng quy trình và kết quả thực tế đáp ứng chính sách cùng yêu cầu được duyệt. Cùng một kịch bản có thể chạy ở hai cấp, với bằng chứng và người chấp nhận khác nhau.

| ID | Kịch bản bắt buộc xem xét | Kết quả mong đợi |
| --- | --- | --- |
| FA-01 | Mua tài sản qua PO, nhận hàng, hóa đơn và chi phí lắp đặt | Tạo đúng hồ sơ; nguyên giá 252 triệu theo giả định; không ghi tăng trước điều kiện vốn hóa |
| FA-02 | Một hóa đơn mua nhiều tài sản có serial riêng | Tạo đúng số lượng tài sản, liên kết hóa đơn, không trùng mã/giá trị |
| FA-03 | Tài sản đang lắp đặt chưa đưa vào sử dụng | Tập hợp chi phí ở trạng thái phù hợp; chưa trích khấu hao trước ngày đủ điều kiện |
| FA-04 | Trích khấu hao đường thẳng từ 01/01/2026 | Tháng đầu 4 triệu; tổng 12 tháng 48 triệu, hao mòn lũy kế và GL khớp |
| FA-05 | Chạy lại lệnh tính khấu hao cùng kỳ | Không tạo bút toán trùng; có thông báo/trạng thái rõ |
| FA-06 | Điều chuyển A → B từ 01/07/2026 | Đổi người/địa điểm nếu có; A chịu 24 triệu và B chịu 24 triệu trong năm; tổng không đổi |
| FA-07 | Đề nghị điều chuyển nhưng thiếu quyền phê duyệt | Không hoàn tất chuyển trạng thái; có nhật ký và thông báo |
| FA-08 | Nâng cấp tài sản, thay đổi thời gian hữu ích theo phê duyệt | Lịch mới được mô phỏng/ghi nhận đúng, giữ lịch sử và phê duyệt |
| FA-09 | Kiểm kê thiếu tài sản so với hồ sơ | Tạo ngoại lệ cần xử lý; không tự động xóa asset master |
| FA-10 | Bán ngày 31/03/2027 theo dữ liệu mẫu | Hao mòn 60 triệu, giá trị còn lại 192 triệu, kết quả ròng minh họa 13 triệu |
| FA-11 | Tài sản đã ghi giảm vẫn bị đưa vào lịch khấu hao kỳ sau | Hệ thống loại trừ và cảnh báo hoặc từ chối theo thiết kế |
| FA-12 | Chuyển số dư từ hệ thống cũ tại 31/12/2026 | Nguyên giá 252, hao mòn 48, giá trị còn lại 204 triệu; tháng đầu không khấu hao trùng |
| FA-13 | Tài sản đã khấu hao hết nhưng còn hiện vật | Vẫn xuất hiện trong danh sách kiểm kê/quản lý; không bị xóa tự động |
| FA-14 | Đối soát FA với GL sau ghi tăng, khấu hao, điều chuyển và ghi giảm | Tổng theo nhóm, pháp nhân, kỳ khớp; các khoản sai lệch có nguyên nhân |

Ví dụ FA-01, FA-04, FA-06 và FA-10 nối thành một **kịch bản đầu-cuối thống nhất**; nên kiểm tra cả các chứng từ phát sinh, nhật ký duyệt, thời gian hiệu lực và bút toán, không chỉ nhìn số dư cuối.

### 13.2. Bằng chứng nghiệm thu phù hợp

Mỗi test case cần dữ liệu đầu vào, điều kiện ban đầu, bước thực hiện, vai trò, kết quả kỳ vọng, kết quả thực tế, chứng cứ và người xác nhận. Các bằng chứng có thể gồm mã tài sản, chứng từ nguồn, ảnh màn hình đã xử lý dữ liệu nhạy cảm, bút toán GL, lịch khấu hao và báo cáo đối soát.

Quy định rõ **mức độ lỗi**: sai nguyên giá/khấu hao, ghi trùng, chuyển trạng thái thiếu quyền hoặc lệch FA–GL thường ảnh hưởng nghiệm thu nghiêm trọng hơn lỗi trình bày. Tuy nhiên, ngưỡng chấp nhận lỗi và quyết định go/no-go phải được dự án phê duyệt, không dùng một tiêu chuẩn tự phát.

## 14. Vận hành định kỳ, kiểm kê và chỉ số quản trị

### 14.1. Các công việc theo chu kỳ

| Chu kỳ gợi ý | Công việc | Người chịu trách nhiệm |
| --- | --- | --- |
| Khi phát sinh | Ghi tăng, điều chuyển, nâng cấp, thanh lý, cập nhật hiện vật | Bộ phận sử dụng/quản lý tài sản và kế toán tương ứng |
| Hằng kỳ kế toán | Rà soát thay đổi, chạy khấu hao, kiểm tra ngoại lệ, đối soát FA–GL | Kế toán tài sản và kế toán tổng hợp |
| Theo kế hoạch kiểm kê | Quét/kiểm đếm hiện vật, đối chiếu người giữ/địa điểm, xử lý sai lệch | Quản lý tài sản và bộ phận sử dụng; kiểm soát độc lập khi cần |
| Theo kỳ đánh giá | Xem thời gian hữu ích, tình trạng, nhu cầu nâng cấp/thanh lý, chất lượng dữ liệu | Kế toán, kỹ thuật, người quản lý tài sản |
| Khi thay đổi hệ thống/tổ chức | Rà soát quyền, trung tâm chi phí, mapping GL, tích hợp và lịch khấu hao | IT/ERP, kế toán, kiểm soát nội bộ |

“Định kỳ” phụ thuộc lịch đóng sổ, rủi ro và quy chế doanh nghiệp. Cần bảo đảm mỗi công việc có người sở hữu và bằng chứng thay vì chỉ thiết lập một lịch chạy tự động.

### 14.2. Chỉ số theo dõi có ý nghĩa

- **Tỷ lệ đối soát FA–GL đạt:** nhóm tài khoản/sổ/kỳ đã khớp theo ngưỡng duyệt so với tổng cần kiểm tra.
- **Số tài sản thiếu thông tin chủ:** không có người giữ, vị trí hoặc nhóm khấu hao hợp lệ.
- **Tỷ lệ giao dịch điều chuyển có xác nhận hai bên:** phản ánh chất lượng kiểm soát hiện vật.
- **Số tài sản đủ điều kiện nhưng chưa ghi tăng:** cảnh báo chi phí treo hoặc thiếu hồ sơ nghiệm thu.
- **Tỷ lệ chênh lệch kiểm kê được giải quyết:** theo mức quan trọng, tuổi tồn và người chịu trách nhiệm.
- **Tỷ lệ lỗi khấu hao/cấu hình:** thiếu kỳ, chạy trùng, sai phân bổ, tài sản đã ghi giảm vẫn khấu hao.
- **Thời gian xử lý thanh lý:** từ phê duyệt đến hoàn tất hiện vật và sổ sách.

Đừng coi **tài sản khấu hao hết còn sử dụng** tự thân là lỗi. Chỉ số này có thể phục vụ đánh giá vòng đời, nhưng kết luận phải xét tình trạng và chính sách quản trị tài sản.

## 15. Bài tập tổng hợp

**Đề bài.** Một doanh nghiệp triển khai ERP để quản lý dây chuyền sản xuất. Sau khi nghiệm thu, kế toán xác nhận một tài sản có:

- Giá mua đủ điều kiện ghi nhận: **180.000.000 đồng**.
- Chi phí lắp đặt trực tiếp đủ điều kiện vốn hóa: **20.000.000 đồng**.
- Chi phí đào tạo sau khi dây chuyền sẵn sàng: **6.000.000 đồng**, giả định ghi chi phí kỳ.
- Giá trị thanh lý ước tính: **20.000.000 đồng**.
- Thời gian hữu ích: **5 năm (60 tháng)**, khấu hao đường thẳng.
- Ngày đủ điều kiện và bắt đầu khấu hao theo chính sách ví dụ: **01/01/2026**.
- Bộ phận X sử dụng từ tháng 1 đến hết tháng 4; bộ phận Y nhận điều chuyển có hiệu lực **01/05/2026**.
- Doanh nghiệp bán tài sản ngày **31/12/2026**, giả định tính đủ 12 tháng khấu hao, giá bán trước thuế **190.000.000 đồng** và chi phí bán **4.000.000 đồng**. Không có giảm giá trị hoặc thay đổi ước tính trong năm.

Yêu cầu:

1. Tính **nguyên giá**, **giá trị tính khấu hao**, **khấu hao tháng** và **khấu hao cả năm**. Giải thích vì sao 6 triệu chi phí đào tạo không được cộng vào nguyên giá **theo giả định đề bài**.
2. Tính khấu hao phân bổ cho **X** và **Y**, cùng giá trị còn lại trước khi bán. Việc điều chuyển có làm thay đổi nguyên giá và hao mòn lũy kế không?
3. Tính **kết quả ròng minh họa** của giao dịch bán, chưa xét thuế.
4. Viết danh sách **ít nhất sáu bước/điểm kiểm soát** mà ERP phải hỗ trợ từ ghi tăng đến ghi giảm.
5. Đề xuất **bốn kịch bản SIT/UAT** và nêu hai loại bằng chứng để kiểm tra FA–GL.
6. Nếu chuyển dữ liệu sang ERP mới vào **01/07/2026**, hãy xác định nguyên giá, hao mòn lũy kế và giá trị còn lại tại **30/06/2026**, giả định hệ thống cũ đã ghi khấu hao đủ sáu tháng; nêu nguy cơ khi chạy lại khấu hao kỳ cũ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Nguyên giá = `180 + 20 = 200 triệu đồng`. Theo giả định, 6 triệu đào tạo là chi phí kỳ. Giá trị tính khấu hao = `200 − 20 = 180 triệu`; khấu hao tháng = `180 / 60 = 3 triệu`; cả năm = `3 × 12 = 36 triệu`.
2. X chịu tháng 1–4: `3 × 4 = 12 triệu`. Y chịu tháng 5–12: `3 × 8 = 24 triệu`. Giá trị còn lại trước bán = `200 − 36 = 164 triệu`. Điều chuyển nội bộ cùng pháp nhân chỉ đổi bộ phận/cost center và lịch sử quản lý trong tình huống này.
3. Kết quả ròng minh họa = `190 − 4 − 164 = 22 triệu đồng lãi` (chưa xét thuế, không có điều chỉnh khác).
4. Ví dụ: phê duyệt mua, đối chiếu nghiệm thu, vốn hóa nguyên giá, khóa tham số khấu hao, tính và kiểm tra khấu hao, phê duyệt điều chuyển, thay đổi cost center theo ngày hiệu lực, quyết định bán, ghi giảm và dừng khấu hao, đối soát GL.
5. Có thể kiểm thử: ghi tăng từ PO/AP đúng 200 triệu; khấu hao 3 triệu/tháng không chạy trùng; điều chuyển sang Y từ 01/05 và phân bổ đúng 12/24; bán 31/12 dừng khấu hao và tính kết quả 22 triệu. Chứng cứ gồm lịch khấu hao từng tài sản và bút toán sổ cái; bổ sung chứng từ nguồn/nhật ký phê duyệt.
6. Tại 30/06: nguyên giá 200 triệu, hao mòn lũy kế `3 × 6 = 18 triệu`, giá trị còn lại 182 triệu. ERP mới phải nhận số dư này, bắt đầu kỳ khấu hao tiếp theo đúng quy tắc; chạy lại tháng 1–6 sẽ ghi trùng 18 triệu.

</details>

## 16. Checklist triển khai và nghiệm thu quy trình quản lý tài sản

- [ ] Đã phân định tài sản cố định, chi phí kỳ, công trình đang đầu tư và các loại tài sản đặc thù theo chính sách.
- [ ] Có quy tắc tạo **mã tài sản duy nhất**, nhóm, pháp nhân, đơn vị, người giữ, vị trí, chứng từ nguồn.
- [ ] Đã xác định điều kiện ghi tăng và ngày hiệu lực theo quy định; các khoản cấu thành nguyên giá có phê duyệt.
- [ ] Các tham số khấu hao (sổ, phương pháp, thời gian hữu ích, giá trị thanh lý, tài khoản, ngày hiệu lực) được kiểm soát.
- [ ] ERP tính được khấu hao định kỳ, xử lý làm tròn, tài sản ghi tăng giữa kỳ, thay đổi ước tính, dừng/ghi giảm theo chính sách.
- [ ] Có lịch sử điều chuyển hiện vật và thay đổi trung tâm chi phí; không làm mất dữ liệu các kỳ trước.
- [ ] Có quy trình cho nâng cấp, sửa chữa, kiểm kê, mất mát, thay đổi giá trị và các ngoại lệ.
- [ ] Thanh lý/ghi giảm yêu cầu thẩm quyền, chứng từ, giá trị còn lại và xử lý khoản thu/chi phí theo quy định.
- [ ] Tài sản ghi giảm không khấu hao kỳ sau; tài sản khấu hao hết còn dùng vẫn được quản lý hiện vật.
- [ ] Đã xác nhận trách nhiệm và kiểm soát giữa mua hàng, tài sản, kế toán, bộ phận sử dụng và IT.
- [ ] Có đối soát FA–GL theo pháp nhân, nhóm, sổ, kỳ; xử lý chênh lệch dựa trên chứng cứ.
- [ ] Dữ liệu chuyển đổi bảo toàn nguyên giá, hao mòn lũy kế, giá trị còn lại và ngày hiệu lực; có diễn tập migration.
- [ ] Có SIT/UAT cho chuỗi ghi tăng–khấu hao–điều chuyển–ghi giảm, bao gồm lỗi dữ liệu/quyền và thời điểm cuối kỳ.
- [ ] Người dùng nghiệp vụ và kế toán đã xác nhận kết quả bằng kịch bản thật; tài liệu vận hành và hỗ trợ sau go-live được bàn giao.

**Điểm cần ghi nhớ:** quản lý tài sản trên ERP không đơn thuần là một bảng tính khấu hao. Đó là **chuỗi giao dịch có kiểm soát từ hình thành đến ghi giảm**, liên kết tài sản vật lý với mua sắm, nghiệm thu, hồ sơ kế toán, bộ phận sử dụng và sổ cái. Khi triển khai đúng luồng, phân quyền rõ và đối soát dữ liệu xuyên giai đoạn, doanh nghiệp mới có thể tin vào nguyên giá, chi phí khấu hao, giá trị còn lại và kết quả thanh lý trên hệ thống ERP.

