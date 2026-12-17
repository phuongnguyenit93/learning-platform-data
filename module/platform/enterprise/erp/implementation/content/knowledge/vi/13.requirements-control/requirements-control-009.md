# Xử lý mâu thuẫn yêu cầu giữa phòng ban hoặc đơn vị

## 1. Vì sao mâu thuẫn yêu cầu là vấn đề trọng yếu trong triển khai ERP?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP kết nối các quy trình đầu cuối như mua hàng đến thanh toán (*Procure-to-Pay*), bán hàng đến thu tiền (*Order-to-Cash*), ghi nhận đến báo cáo (*Record-to-Report*), quản lý kho và nhân sự. Vì vậy, yêu cầu của một phòng ban có thể ảnh hưởng trực tiếp đến cách làm việc, dữ liệu, quyền và chỉ tiêu của nhiều phòng ban khác.

**Mâu thuẫn yêu cầu** xảy ra khi hai hay nhiều bên đưa ra yêu cầu, quy tắc hoặc kết quả mong muốn không thể đồng thời đáp ứng trong cùng điều kiện, hoặc khi cách diễn giải của họ dẫn đến hành vi hệ thống khác nhau. Mâu thuẫn có thể xuất hiện giữa:

- Hai phòng ban trong cùng pháp nhân, ví dụ bán hàng muốn giao ngay còn tài chính yêu cầu chặn giao hàng khi khách hàng vượt hạn mức.
- Các đơn vị/chi nhánh/pháp nhân, ví dụ một đơn vị muốn giữ quy trình duyệt riêng trong khi chương trình yêu cầu quy trình chung.
- Chủ quy trình và CNTT, ví dụ nghiệp vụ yêu cầu dữ liệu cập nhật tức thời trong khi kiến trúc hiện tại chỉ hỗ trợ đồng bộ theo lô.
- Người dùng và kiểm soát nội bộ, ví dụ người dùng muốn tự sửa thông tin nhà cung cấp nhưng kiểm soát yêu cầu phân tách người tạo và người duyệt.
- Nhiều yêu cầu cùng sử dụng một nguồn dữ liệu hoặc nguồn lực nhưng đặt ra các định nghĩa, ưu tiên và thời hạn khác nhau.

Nếu không xử lý sớm, mâu thuẫn có thể tạo ra thiết kế chắp vá, cấu hình trùng lặp, tùy biến không cần thiết, quyền xung đột, báo cáo không nhất quán, kiểm thử không thể nghiệm thu và tranh chấp phạm vi với đối tác. Khi phát hiện muộn trong UAT hoặc sát go-live, chi phí sửa đổi thường cao hơn vì thiết kế, dữ liệu, tích hợp, đào tạo và kế hoạch chuyển đổi đã phụ thuộc vào quyết định trước đó.

**Mục tiêu xử lý không phải là tìm bên thắng cuộc.** Mục tiêu là làm rõ kết quả kinh doanh và ràng buộc, đưa ra phương án có thể kiểm chứng, chọn quyết định đúng thẩm quyền và ghi nhận lý do để các bên thực hiện thống nhất.

## 2. Nhận diện đúng loại mâu thuẫn trước khi giải quyết

Không phải mọi khác biệt ý kiến đều là mâu thuẫn thực sự. Trước khi tổ chức họp giải quyết, cần phân loại để tránh tranh luận về giải pháp khi vấn đề thực tế chỉ là thiếu định nghĩa hoặc thiếu dữ liệu.

| Loại vấn đề | Dấu hiệu | Ví dụ ERP | Cách xử lý ban đầu |
|---|---|---|---|
| **Mâu thuẫn mục tiêu** | Các bên tối ưu các kết quả khác nhau. | Bán hàng muốn giảm thời gian duyệt đơn; tài chính muốn giảm rủi ro tín dụng. | Làm rõ mục tiêu chung, mức rủi ro chấp nhận và đánh đổi. |
| **Mâu thuẫn quy tắc nghiệp vụ** | Hai quy tắc đưa ra kết quả trái nhau cho cùng tình huống. | Kho muốn cho xuất hàng khi thiếu chứng từ; kiểm soát yêu cầu không xuất. | Xác định điều kiện bắt buộc, căn cứ và thẩm quyền quyết định. |
| **Mâu thuẫn định nghĩa dữ liệu** | Cùng một thuật ngữ nhưng mỗi bên hiểu khác. | “Doanh thu” của bán hàng là đơn đã xác nhận; tài chính chỉ ghi nhận khi đủ điều kiện kế toán. | Chuẩn hóa thuật ngữ, sự kiện ghi nhận, nguồn dữ liệu và thời điểm chốt. |
| **Mâu thuẫn phạm vi** | Các bên không thống nhất yêu cầu đã nằm trong hợp đồng hay chưa. | Đơn vị yêu cầu thêm báo cáo hoặc quy trình không có trong SOW. | Đối chiếu baseline, yêu cầu, thiết kế và cơ chế change request. |
| **Mâu thuẫn ưu tiên/thời hạn** | Các bên cùng cần nguồn lực hoặc kết quả trước những mốc khác nhau. | Tài chính cần đối soát trước đóng sổ; kho cần tính năng mới trước mùa cao điểm. | Đánh giá đường găng, mức độ bắt buộc, phương án theo giai đoạn. |
| **Mâu thuẫn do cách hiểu** | Cùng yêu cầu nhưng diễn giải khác vì từ ngữ hoặc tiêu chí chưa rõ. | “Duyệt nhanh” được hiểu là trong 5 phút hoặc trong 1 ngày làm việc. | Viết lại yêu cầu bằng điều kiện và tiêu chí đo được. |
| **Mâu thuẫn kỹ thuật/kiến trúc** | Nhu cầu không tương thích với khả năng hệ thống hoặc tiêu chuẩn tích hợp. | Đơn vị yêu cầu đồng bộ hai chiều tức thời nhưng hệ thống ngoài chỉ cung cấp batch. | Xác minh giới hạn, phân tích phương án kiến trúc và rủi ro. |
| **Mâu thuẫn về thẩm quyền** | Người đề xuất hoặc người tham gia không có quyền chấp thuận. | Quản lý bộ phận yêu cầu bỏ kiểm soát nhưng không có thẩm quyền chấp nhận rủi ro. | Tra ma trận quyền quyết định, chuyển đúng cấp có thẩm quyền. |

### 2.1. Phân biệt mâu thuẫn với yêu cầu chưa hoàn chỉnh

Một yêu cầu chưa nêu rõ đối tượng, điều kiện, ngoại lệ hoặc người chịu trách nhiệm chưa đủ cơ sở để kết luận nó mâu thuẫn với yêu cầu khác. Ví dụ:

- “Tất cả đơn hàng phải được duyệt nhanh” chưa xác định ai duyệt, loại đơn nào, ngưỡng giá trị hay thời gian tối đa.
- “Báo cáo doanh thu phải khớp với tài chính” chưa định nghĩa thời điểm ghi nhận, loại tiền, thuế, hàng trả lại và giao dịch đang chờ.
- “Mỗi chi nhánh được linh hoạt” chưa nói linh hoạt ở bước nào, trong giới hạn nào và ai phê duyệt.

Trước tiên hãy viết lại mỗi yêu cầu theo cấu trúc **bên yêu cầu – nhu cầu/vấn đề – đối tượng/phạm vi – điều kiện – kết quả mong đợi – tiêu chí chấp nhận – căn cứ – người xác nhận**. Khi đó mới so sánh được hai yêu cầu trên cùng một tình huống.

### 2.2. Phân biệt mâu thuẫn yêu cầu với defect và change request

- **Defect:** giải pháp không đáp ứng yêu cầu hoặc thiết kế đã được phê duyệt. Ví dụ, yêu cầu đã quy định đơn vượt hạn mức phải bị chặn nhưng ERP vẫn cho xuất kho. Cần xử lý theo nghĩa vụ sửa lỗi.
- **Change request (CR):** một bên muốn thay đổi baseline đã được duyệt. Ví dụ, sau khi ký thiết kế một cấp phê duyệt, đơn vị yêu cầu thêm ba cấp theo nhóm khách hàng. Cần đánh giá tác động và phê duyệt thay đổi.
- **Mâu thuẫn chưa được giải quyết:** các yêu cầu đang cạnh tranh hoặc chưa thống nhất trước khi baseline được chốt. Cần có quyết định nghiệp vụ/thiết kế trước khi cấu hình hoặc đưa vào kiểm thử.

Một mâu thuẫn có thể dẫn đến CR nếu quyết định cuối cùng làm thay đổi baseline. Không nên dùng CR để hợp thức hóa việc đối tác không làm đúng yêu cầu đã ký, cũng không nên gọi mọi nhu cầu mới là defect.

## 3. Xác lập nguồn sự thật và nguyên tắc ưu tiên yêu cầu

Muốn giải quyết công bằng, chương trình phải xác định **tài liệu nào đang có hiệu lực, yêu cầu nào có căn cứ và ai được quyết định**. Không thể chỉ dựa trên người nói to hơn hoặc người có chức danh cao hơn trong cuộc họp.

### 3.1. Thu thập hồ sơ làm căn cứ

Tùy giai đoạn dự án, cần kiểm tra:

| Hồ sơ | Nội dung cần đối chiếu |
|---|---|
| Hợp đồng, SOW và phụ lục | Phạm vi, đầu ra, điều kiện nghiệm thu, trách nhiệm, hạng mục bao gồm/loại trừ và cơ chế thay đổi. |
| Mục tiêu kinh doanh và business case | Kết quả cần đạt, chỉ số, lợi ích, giới hạn ngân sách và mức rủi ro được chấp nhận. |
| Danh mục yêu cầu đã duyệt | Mã yêu cầu, nguồn, ưu tiên, phạm vi, tiêu chí chấp nhận và người sở hữu. |
| Quy trình As-Is/To-Be và fit–gap | Luồng liên phòng ban, vai trò, business rule, biến thể và quyết định thiết kế. |
| Chính sách nội bộ và quy định áp dụng | Tài chính, kế toán, thuế, bảo mật, dữ liệu, kiểm soát nội bộ và nghĩa vụ pháp lý. |
| Kiến trúc và tài liệu tích hợp | Nguồn dữ liệu, API, batch, mapping, giới hạn kỹ thuật, retry và xử lý lỗi. |
| Risk/issue/decision log | Rủi ro đã nhận diện, quyết định trước đây, điều kiện và người phê duyệt. |
| Kế hoạch, baseline và resource plan | Mốc, đường găng, nguồn lực, phụ thuộc và ảnh hưởng của lựa chọn. |

Phải dùng đúng phiên bản và thời điểm hiệu lực. Nếu tài liệu mâu thuẫn nhau, ghi nhận xung đột về tài liệu, tra điều khoản thứ tự ưu tiên và chuyển cấp có thẩm quyền; không tự chọn phiên bản thuận lợi cho một bên.

### 3.2. Nguyên tắc ưu tiên theo mức ràng buộc

Một thứ tự xem xét có thể dùng trong workshop:

1. **Nghĩa vụ pháp lý và quy định bắt buộc áp dụng:** yêu cầu có hiệu lực đối với pháp nhân, địa điểm, giao dịch và thời điểm liên quan. Cần người có chuyên môn xác nhận phạm vi áp dụng.
2. **An toàn, bảo mật, kiểm soát tài chính và kiểm soát nội bộ trọng yếu:** không được bỏ qua chỉ vì tiện dụng hoặc nhanh hơn nếu chưa có cơ chế thay thế được phép và phê duyệt đúng thẩm quyền.
3. **Cam kết hợp đồng và baseline đã phê duyệt:** xác định trách nhiệm, phạm vi, tiêu chí và cách xử lý thay đổi.
4. **Mục tiêu và nguyên tắc vận hành toàn doanh nghiệp:** chuẩn hóa dữ liệu, kiểm soát, khả năng hợp nhất và quản trị xuyên đơn vị.
5. **Nhu cầu nghiệp vụ địa phương có căn cứ:** khác biệt sản phẩm, khách hàng, thị trường hoặc mô hình vận hành đã được chứng minh.
6. **Sở thích, thói quen và tiện ích cá nhân:** xem xét sau cùng; thường có thể giải quyết bằng đào tạo, giao diện, báo cáo hoặc thay đổi cách làm.

Đây là khung phân tích, không phải quy tắc pháp lý tự động thay thế hợp đồng hay quy chế doanh nghiệp. Khi luật, hợp đồng và chính sách có xung đột, phải xin ý kiến bộ phận có thẩm quyền; không tự diễn giải thứ tự ưu tiên để hợp thức hóa một phương án.

### 3.3. Dùng nguyên tắc “một lõi, có kiểm soát ngoại lệ”

Trong chương trình nhiều đơn vị, nên ưu tiên một quy trình lõi và dữ liệu chung. Khác biệt địa phương được giữ khi có căn cứ và có thể mô tả thành điều kiện kích hoạt, vai trò, kiểm soát, dữ liệu và tiêu chí nghiệm thu. Tránh hai cực:

- Mỗi đơn vị có một phiên bản riêng, làm tăng chi phí cấu hình, tích hợp, nâng cấp và báo cáo.
- Ép tất cả đơn vị xử lý giống nhau dù có nghĩa vụ pháp lý hoặc rủi ro khác biệt.

Nếu có thể đáp ứng nhiều yêu cầu bằng một quy tắc tham số hóa, ví dụ ngưỡng duyệt theo giá trị đơn và pháp nhân, hãy đánh giá phương án đó trước khi tạo một quy trình tùy biến riêng cho từng bên.

## 4. Quy trình xử lý mâu thuẫn từ phát hiện đến quyết định

Quy trình cần có một đầu mối quản lý, thời hạn phản hồi và cơ chế leo thang. Mọi bên phải biết khi nào yêu cầu được coi là đã thống nhất và ai có quyền đưa quyết định cuối cùng.

~~~~mermaid
flowchart TD
    A[Tiếp nhận các yêu cầu có dấu hiệu mâu thuẫn] --> B[Đăng ký mã và xác định phạm vi]
    B --> C[Chuẩn hóa câu chữ, nguồn và tiêu chí]
    C --> D{Mâu thuẫn thực sự?}
    D -- Chưa --> E[Làm rõ dữ liệu hoặc thuật ngữ]
    E --> C
    D -- Có --> F[Phân tích tác động và căn cứ]
    F --> G[Đề xuất phương án và đánh đổi]
    G --> H[Workshop các bên liên quan]
    H --> I{Đạt đồng thuận trong thẩm quyền?}
    I -- Có --> J[Ghi quyết định và cập nhật baseline]
    I -- Không --> K[Escalate đến cấp có quyền quyết định]
    K --> J
    J --> L[Cấu hình, kiểm thử và xác nhận]
    L --> M[Theo dõi kết quả và đóng vấn đề]
~~~~

### Bước 1 — Tiếp nhận và ghi nhận trung lập

BA, business process owner hoặc PMO ghi nhận từng yêu cầu độc lập, không gộp ngay thành “bên A muốn X, bên B muốn Y”. Mỗi yêu cầu có mã, người đề xuất, đơn vị, ngày nhận, vấn đề cần giải quyết, phạm vi, mức ưu tiên, căn cứ và tài liệu liên quan.

Ghi nguyên ý của bên đề xuất trước khi diễn giải. Nếu đã có baseline, liên kết yêu cầu với mã yêu cầu/thiết kế gốc. Nếu nhiều yêu cầu liên quan cùng một tình huống, tạo một **conflict case** để quản lý quan hệ giữa chúng.

### Bước 2 — Chuẩn hóa và xác minh tình huống

Đặt các yêu cầu vào cùng một kịch bản giao dịch. Làm rõ điều kiện đầu vào, người thực hiện, dữ liệu, trạng thái, thời điểm, kết quả mong đợi và trường hợp ngoại lệ.

Ví dụ “bán hàng cần xuất nhanh” và “tài chính phải kiểm soát hạn mức” có thể không mâu thuẫn nếu đơn trong hạn mức được xử lý tự động, còn đơn vượt ngưỡng phải qua phê duyệt. Mâu thuẫn chỉ rõ khi xác định loại đơn, dữ liệu tín dụng, thời điểm kiểm tra và hành vi hệ thống.

### Bước 3 — Phân tích căn cứ và mức độ bắt buộc

Xác định yêu cầu nào đến từ luật, chính sách, kiểm soát, hợp đồng, mục tiêu chương trình, nhu cầu địa phương hoặc sở thích. Yêu cầu bắt buộc phải có căn cứ, phạm vi và người có trách nhiệm xác nhận. Không chấp nhận một câu “pháp chế yêu cầu” nếu chưa có người phụ trách xác nhận nội dung và cách áp dụng.

Nếu hai yêu cầu cùng có vẻ bắt buộc, cần kiểm tra liệu chúng áp dụng cho cùng giao dịch, cùng pháp nhân, cùng thời điểm và cùng điều kiện hay không. Có thể một yêu cầu chỉ áp dụng cho giao dịch xuất khẩu, còn yêu cầu kia áp dụng cho giao dịch nội địa.

### Bước 4 — Phân tích tác động xuyên quy trình

Không chỉ xem màn hình nơi phát sinh yêu cầu. Lập ma trận tác động đến:

- Quy trình đầu cuối và bàn giao giữa các phòng ban.
- Dữ liệu chủ, dữ liệu giao dịch, nguồn dữ liệu chuẩn và báo cáo.
- Quyền, vai trò, SoD, phê duyệt và nhật ký kiểm toán.
- Tích hợp, API/batch, đồng bộ, retry và đối soát.
- Kế toán, thuế, công nợ, tồn kho và báo cáo quản trị.
- Kiểm thử SIT/UAT, regression, hiệu năng và bảo mật.
- Đào tạo, cutover, vận hành, hỗ trợ và chi phí duy trì.
- Phạm vi hợp đồng, nguồn lực, tiến độ, đường găng và các wave khác.

Ghi rõ điều gì bị ảnh hưởng, ai chịu trách nhiệm, mức độ nghiêm trọng và bằng chứng cần kiểm tra.

### Bước 5 — Xây dựng nhiều phương án

Không chỉ đưa ra hai lựa chọn nguyên trạng của các phòng ban. Hãy tìm phương án thứ ba có thể đáp ứng mục tiêu chung, chẳng hạn:

- Quy tắc chung với ngưỡng/điều kiện khác nhau theo loại giao dịch.
- Một luồng chuẩn, thêm nhánh có kiểm soát cho trường hợp bắt buộc.
- Chia thành hai giai đoạn, có biện pháp tạm được phê duyệt.
- Thay đổi thời điểm kiểm tra hoặc nguồn dữ liệu nhưng vẫn giữ kiểm soát.
- Sử dụng tính năng chuẩn/cấu hình ERP thay cho tùy biến.
- Giữ nguyên baseline và từ chối yêu cầu nếu lợi ích không tương xứng hoặc rủi ro không chấp nhận được.

Mỗi phương án phải có lợi ích, bất lợi, chi phí, thời gian, rủi ro còn lại, điều kiện tiên quyết và cách nghiệm thu.

### Bước 6 — Tổ chức workshop giải quyết

Mời đúng người hiểu quy trình và có quyền quyết định: chủ quy trình, đại diện các phòng ban, chủ dữ liệu, CNTT/kiến trúc sư, tài chính, kiểm soát nội bộ, pháp lý/tuân thủ khi cần, PM và đối tác triển khai.

Workshop nên đi theo trình tự:

1. Xác nhận vấn đề và phạm vi, không tranh luận về cá nhân hoặc lịch sử bất đồng.
2. Để từng bên giải thích mục tiêu, căn cứ và hậu quả nếu không đáp ứng.
3. Xác minh dữ liệu và ràng buộc thực tế.
4. So sánh phương án theo cùng bộ tiêu chí.
5. Thống nhất quyết định trong thẩm quyền hoặc ghi rõ nội dung cần escalates.
6. Xác nhận người thực hiện, người kiểm tra, thời hạn và bằng chứng.

Nếu chưa đủ dữ liệu, ghi **pending information** với người cung cấp và ngày cần có; không ép đồng thuận giả tạo trong cuộc họp.

### Bước 7 — Ra quyết định và ghi nhận

Quyết định phải nêu: yêu cầu được chấp nhận/từ chối/hoãn, phạm vi áp dụng, lý do, người phê duyệt, điều kiện, rủi ro được chấp nhận, hành động tiếp theo và ngày hiệu lực. Nếu quyết định làm đổi baseline, cập nhật yêu cầu, thiết kế, kế hoạch, chi phí và hợp đồng theo quy trình CR.

### Bước 8 — Triển khai, kiểm thử và đóng conflict case

Liên kết quyết định với cấu hình, test case và kết quả UAT. Đóng vấn đề chỉ khi:

- Các bên đã được thông báo và hiểu quyết định.
- Tài liệu/baseline được cập nhật đúng phiên bản.
- Giải pháp đã được kiểm thử với các kịch bản xung đột và ngoại lệ.
- Người có thẩm quyền xác nhận kết quả.
- Tồn đọng có chủ sở hữu và thời hạn, hoặc đã được đóng.

## 5. Phân tích tác động và tiêu chí lựa chọn phương án

Một quyết định có thể thỏa mãn một phòng ban nhưng làm tăng rủi ro hoặc chi phí cho toàn doanh nghiệp. Vì vậy cần đánh giá theo tiêu chí chung thay vì chỉ dựa vào mức độ hài lòng của từng bên.

### 5.1. Ma trận đánh giá phương án

| Tiêu chí | Câu hỏi |
|---|---|
| Tuân thủ và bắt buộc | Có đáp ứng luật, chính sách, hợp đồng và kiểm soát không? Ai xác nhận? |
| Giá trị kinh doanh | Có giải quyết vấn đề gốc và hỗ trợ mục tiêu chương trình không? |
| Tính nhất quán | Có duy trì quy trình, dữ liệu và báo cáo chung giữa các đơn vị không? |
| Tính khả thi ERP | Có thể cấu hình chuẩn, tích hợp, kiểm thử và nâng cấp an toàn không? |
| Kiểm soát và truy vết | Có phân quyền đúng, log đầy đủ, đối soát và xử lý ngoại lệ không? |
| Trải nghiệm và năng suất | Tác động đến thời gian, thao tác, lỗi và khối lượng công việc của người dùng ra sao? |
| Chi phí vòng đời | Bao gồm triển khai, license, bảo trì, hỗ trợ, đào tạo và nâng cấp? |
| Tiến độ và phụ thuộc | Có ảnh hưởng đường găng, wave, cutover hoặc kỳ nghiệp vụ không? |
| Khả năng mở rộng | Có dùng được khi tăng pháp nhân, kho, sản phẩm, người dùng và giao dịch không? |
| Khả năng vận hành | Ai sở hữu, giám sát, hỗ trợ và xử lý khi có lỗi? |

Không nhất thiết mọi tiêu chí đều có điểm số. Các điều kiện bắt buộc có thể dùng dạng **pass/fail**; các yếu tố còn lại mới dùng thang điểm hoặc trọng số để so sánh. Tránh dùng điểm tổng để hợp thức hóa phương án vi phạm một hard gate.

### 5.2. Khi nào dùng phân tích định lượng?

Khi có dữ liệu, có thể so sánh chi phí và lợi ích theo thời gian. Ví dụ:

\[
\text{Tổng chi phí sở hữu (TCO)} =
\text{Chi phí triển khai} + \text{Chi phí vận hành} + \text{Chi phí thay đổi/nâng cấp}
\]

\[
\text{Lợi ích ròng ước tính} =
\text{Lợi ích định lượng} - \text{Chi phí tăng thêm}
\]

Nếu không thể quy đổi lợi ích thành tiền, ghi các chỉ số thay thế như thời gian xử lý, tỷ lệ lỗi, mức rủi ro, số giao dịch phải làm lại hoặc số ngày đóng sổ. Nêu giả định và độ tin cậy của dữ liệu; không tạo số chính xác giả khi chưa có cơ sở.

### 5.3. Ví dụ ma trận chấm điểm có điều kiện

Giả sử ba phương án cho quy trình duyệt đơn bán được đánh giá trên thang 1–5, trong đó 5 là tốt nhất. Trọng số và điểm chỉ là **minh họa**:

| Tiêu chí | Trọng số | A: duyệt mọi đơn thủ công | B: tự động theo ngưỡng | C: bỏ chặn để giao nhanh |
|---|---:|---:|---:|---:|
| Kiểm soát rủi ro tín dụng | 30% | 4 | 5 | 1 |
| Tốc độ xử lý đơn | 20% | 2 | 4 | 5 |
| Tính nhất quán toàn doanh nghiệp | 15% | 3 | 5 | 2 |
| Khả thi và dễ vận hành | 15% | 4 | 4 | 4 |
| Chi phí vòng đời | 10% | 3 | 4 | 5 |
| Truy vết và kiểm toán | 10% | 4 | 5 | 1 |
| **Điểm quy đổi minh họa** | **100%** | **3,35** | **4,55** | **2,80** |

Phương án C dù có tốc độ và chi phí ngắn hạn tốt nhưng nếu bỏ kiểm soát tín dụng bắt buộc thì bị loại bởi hard gate, bất kể điểm tổng. Phương án B có thể là lựa chọn tốt hơn nếu ERP hỗ trợ quy tắc ngưỡng và nguồn dữ liệu công nợ đủ tin cậy; nếu không, cần thiết kế thêm kiểm soát trước khi phê duyệt.

## 6. Thương lượng và tìm phương án dung hòa giữa các phòng ban

### 6.1. Bắt đầu từ lợi ích, không khóa vào giải pháp

Khi phòng ban đưa ra một yêu cầu, hãy hỏi **vấn đề nào khiến họ cần yêu cầu đó**. Ví dụ:

- Bán hàng yêu cầu bỏ bước duyệt vì sợ mất khách; lợi ích thực là rút ngắn thời gian phản hồi đơn hàng.
- Tài chính yêu cầu duyệt mọi đơn vì muốn giảm nợ xấu; lợi ích thực là kiểm soát rủi ro tín dụng.
- Kho yêu cầu in phiếu riêng vì cần biết lô hàng và người giao; lợi ích thực là truy xuất và kiểm soát bàn giao.

Khi làm rõ lợi ích, có thể thiết kế phương án giải quyết nguyên nhân thay vì giữ nguyên cách làm được đề xuất.

### 6.2. Dùng câu hỏi trung lập

- “Tình huống nào khiến quy trình hiện tại không đáp ứng?”
- “Nếu không có bước này, rủi ro cụ thể là gì và xảy ra với loại giao dịch nào?”
- “Có bằng chứng hoặc dữ liệu nào cho thấy mức độ ảnh hưởng?”
- “Yêu cầu có áp dụng cho tất cả đơn vị hay chỉ một nhóm giao dịch?”
- “Có cách nào đạt cùng kết quả với ít bước hoặc ít tùy biến hơn?”
- “Điều kiện nào giúp bên anh/chị chấp nhận một phương án khác?”
- “Ai có quyền xác nhận rủi ro và quyết định cuối cùng?”

Tránh câu hỏi quy kết như “Tại sao phòng ban này luôn làm khác?” hoặc “Ai chịu trách nhiệm nếu không làm theo?”. Cách hỏi trung lập giúp các bên tập trung vào tình huống và tiêu chí.

### 6.3. Các kỹ thuật dung hòa

| Kỹ thuật | Khi phù hợp | Ví dụ ERP |
|---|---|---|
| **Quy tắc theo ngưỡng** | Mức rủi ro tăng theo giá trị hoặc điều kiện giao dịch. | Đơn dưới ngưỡng và đủ hạn mức tự động đi tiếp; đơn vượt ngưỡng cần phê duyệt. |
| **Phân nhánh theo dữ liệu** | Khác biệt có thể nhận diện từ loại giao dịch, pháp nhân, SKU hoặc thị trường. | Hàng quản lý lô có thêm kiểm tra chất lượng; hàng thường theo luồng chuẩn. |
| **Chuẩn hóa đầu ra, linh hoạt cách thực hiện** | Các đơn vị có thể dùng công cụ khác nhau nhưng cần cùng kết quả và kiểm soát. | Hệ thống vận chuyển khác nhau nhưng trả về bộ trạng thái giao hàng chung. |
| **Tách quyền tạo và quyền phê duyệt** | Người dùng cần thao tác nhanh nhưng kiểm soát vẫn phải được giữ. | Nhân viên bán hàng lập đơn; tài chính duyệt đơn vượt hạn mức. |
| **Xử lý theo giai đoạn** | Chưa đủ thời gian hoặc dữ liệu để triển khai phương án đầy đủ. | Dùng kiểm soát tạm được duyệt trong wave đầu, tự động hóa ở giai đoạn sau. |
| **Pilot có giới hạn** | Cần kiểm chứng giả định trước khi áp dụng rộng. | Thử quy tắc mới ở một nhóm đơn/đơn vị với tiêu chí thành công và ngày kết thúc. |
| **Định nghĩa dữ liệu chung** | Các bên tranh luận do dùng thuật ngữ hoặc thời điểm ghi nhận khác nhau. | Thống nhất “đơn đã xác nhận”, “doanh thu kế toán” và “hàng đã giao”. |

### 6.4. Khi không thể đạt đồng thuận

Không kéo dài workshop vô hạn hoặc để đội triển khai tự chọn. Khi các bên không thống nhất:

1. Ghi lại các phương án, căn cứ, lợi ích và rủi ro còn tranh luận.
2. Chỉ ra phần nào là nghĩa vụ bắt buộc, phần nào thuộc quyết định chính sách và phần nào là lựa chọn kinh doanh.
3. Xác định cấp có thẩm quyền: process owner, functional council, CCB, steering committee hoặc người ký hợp đồng.
4. Đề xuất quyết định cần có và hạn cuối để không ảnh hưởng lịch.
5. Trong thời gian chờ, không cấu hình một phương án gây thay đổi baseline hoặc làm mất kiểm soát nếu chưa được phép.

Người ra quyết định phải có quyền chấp thuận phạm vi/rủi ro/chi phí tương ứng. Nếu nội dung thuộc chuyên môn pháp lý, thuế, kế toán hoặc an toàn thông tin, phải có xác nhận chuyên môn trước khi cấp quản trị chấp thuận phương án.

## 7. Vai trò và thẩm quyền giải quyết mâu thuẫn

| Vai trò | Trách nhiệm |
|---|---|
| **Người yêu cầu** | Mô tả nhu cầu, tình huống, lợi ích và bằng chứng; xác nhận yêu cầu sau khi làm rõ. |
| **Business analyst/process analyst** | Chuẩn hóa câu chữ, phân tích tình huống, liên kết yêu cầu và duy trì conflict log. |
| **Chủ quy trình đầu cuối** | Cân bằng mục tiêu giữa các phòng ban, xác nhận quy trình chung và đề xuất phương án. |
| **Chủ phòng ban/đơn vị** | Cung cấp ràng buộc, nguồn lực và xác nhận tác động tại đơn vị. |
| **Chủ dữ liệu** | Xác nhận định nghĩa, nguồn chuẩn, chất lượng và cách đối soát dữ liệu. |
| **CNTT/solution architect** | Đánh giá khả thi, kiến trúc, tích hợp, bảo mật, khả năng mở rộng và chi phí kỹ thuật. |
| **Tài chính/kiểm soát nội bộ** | Đánh giá tác động kế toán, công nợ, SoD, phê duyệt và kiểm soát rủi ro. |
| **Pháp chế/thuế/tuân thủ** | Xác nhận nghĩa vụ bắt buộc và phạm vi áp dụng khi có liên quan. |
| **PM/PMO** | Điều phối thời hạn, phụ thuộc, nguồn lực, tác động baseline và escalation. |
| **CCB/steering committee** | Quyết định các xung đột vượt thẩm quyền hoặc ảnh hưởng lớn đến phạm vi, ngân sách, lịch và rủi ro. |
| **Đối tác triển khai** | Phân tích giải pháp, ước tính, nêu giới hạn và thực hiện quyết định đã được phê duyệt. |

### 7.1. RACI tham khảo

| Hoạt động | BA | Chủ quy trình | CNTT/chuyên môn | PMO | CCB/SteerCo |
|---|---|---|---|---|---|
| Ghi nhận và chuẩn hóa yêu cầu | R | A | C | C | I |
| Xác minh căn cứ nghiệp vụ | R | A | C | I | I |
| Đánh giá kỹ thuật và dữ liệu | C | A | R | C | I |
| Phân tích lịch, chi phí và nguồn lực | C | C | C | A/R | I |
| Đề xuất phương án | R | A | R | C | I |
| Quyết định trong thẩm quyền | I | A/R | C | C | I |
| Quyết định vượt thẩm quyền | C | C | C | R | A |
| Cập nhật baseline và kiểm thử | R | A | R | R | I |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Cần điều chỉnh ma trận theo cơ cấu thực tế và chỉ định một A cho từng quyết định. RACI không tự tạo quyền phê duyệt hợp đồng hoặc chấp nhận rủi ro; các quyền đó phải theo quy chế chính thức.

## 8. Quản lý hồ sơ và truy vết quyết định

### 8.1. Conflict register

Mỗi conflict case nên có:

| Trường | Nội dung |
|---|---|
| Conflict ID | Mã duy nhất, ngày phát hiện và trạng thái. |
| Các requirement ID liên quan | Mã, phiên bản, người đề xuất và nguồn. |
| Tình huống xung đột | Mô tả điều kiện chung và kết quả trái nhau. |
| Phạm vi | Phòng ban, pháp nhân, phân hệ, quy trình và loại giao dịch. |
| Căn cứ | Luật/chính sách, hợp đồng, business case, thiết kế hoặc dữ liệu. |
| Tác động | Quy trình, dữ liệu, quyền, tích hợp, tài chính, lịch, kiểm thử và vận hành. |
| Phương án | Các lựa chọn, ưu/nhược điểm, chi phí, rủi ro và giả định. |
| Quyết định | Chấp nhận, từ chối, hoãn, điều kiện, lý do và người ký. |
| Hành động | Người chịu trách nhiệm, hạn, đầu ra và bằng chứng đóng. |
| Truy vết | Thiết kế, cấu hình, CR, test case, kết quả UAT và phiên bản baseline. |

### 8.2. Decision log

Conflict register theo dõi vấn đề; **decision log** lưu quyết định chính thức. Mỗi quyết định cần nêu:

- Quyết định nào được đưa ra và tại sao.
- Những lựa chọn đã xem xét và lý do loại bỏ.
- Người có thẩm quyền, người tham vấn và ngày hiệu lực.
- Phạm vi áp dụng, ngoại lệ, giả định và rủi ro còn lại.
- Tài liệu/baseline phải cập nhật.
- Điều kiện xem xét lại nếu giả định thay đổi.

Không ghi “đã thống nhất trong cuộc họp” nếu không có nội dung quyết định, người chấp thuận và phạm vi. Một quyết định có thể được thay thế sau này, nhưng cần giữ lịch sử phiên bản.

### 8.3. Truy vết từ yêu cầu đến nghiệm thu

Chuỗi truy vết điển hình:

~~~~text
Business objective
   -> Requirement ID
      -> Conflict ID (nếu có)
         -> Decision ID
            -> To-Be / Business Rule / Solution Design
               -> Configuration / Integration / Data / Role
                  -> SIT / UAT Test Case
                     -> Test Result / Evidence
                        -> Acceptance / Sign-off
~~~~

Nếu quyết định thay đổi một rule, tất cả test case và tài liệu chịu tác động phải được xác định. Không chỉ sửa sơ đồ mà bỏ quên mapping, báo cáo, phân quyền hoặc tài liệu hướng dẫn.

## 9. Ví dụ thực tế: mâu thuẫn giữa bán hàng, tài chính và kho

### 9.1. Bối cảnh

Một doanh nghiệp phân phối triển khai ERP cho ba chi nhánh. Bán hàng muốn đơn đã được tạo và xác nhận có thể xuất kho ngay để giữ thời gian giao hàng. Tài chính yêu cầu không giao hàng nếu khách hàng vượt hạn mức tín dụng hoặc còn khoản nợ quá hạn. Kho muốn có phiếu xuất được duyệt trước khi lấy hàng và không muốn chịu trách nhiệm khi đơn thay đổi sau khi đã soạn hàng.

Ba yêu cầu ban đầu:

| Bên | Yêu cầu | Lợi ích mong muốn |
|---|---|---|
| Bán hàng | Cho phép đơn hàng đi nhanh, hạn chế chờ phê duyệt. | Giảm thời gian giao hàng và giữ trải nghiệm khách hàng. |
| Tài chính | Chặn đơn vượt hạn mức hoặc có nợ quá hạn chưa được xử lý. | Giảm rủi ro công nợ và giao hàng không thu được tiền. |
| Kho | Chỉ soạn/xuất theo đơn đã được xác nhận, không thay đổi tùy tiện. | Tránh nhầm hàng, sai số lượng và tranh chấp trách nhiệm. |

### 9.2. Làm rõ điều kiện và dữ liệu

Nhóm phân tích xác định:

- “Đơn hàng nhanh” là đơn đủ dữ liệu, giá và khách hàng hợp lệ; mục tiêu thời gian xử lý cần được đo.
- Hạn mức tín dụng lấy từ hồ sơ khách hàng và số dư công nợ; phải xác định thời điểm cập nhật, khoản chưa đối soát và quy tắc tính nợ quá hạn.
- Kho chỉ bắt đầu soạn hàng sau khi đơn có trạng thái cho phép; thay đổi số lượng hoặc mặt hàng sau khi soạn phải tạo trạng thái xử lý lại.
- Đơn trong hạn mức không cần người tài chính duyệt thủ công từng lần nếu chính sách cho phép; đơn vượt ngưỡng hoặc có ngoại lệ phải được phê duyệt.

### 9.3. Phương án dung hòa

Thiết kế một luồng chuẩn:

1. Bán hàng tạo đơn; ERP kiểm tra dữ liệu khách hàng, giá và điều kiện tín dụng.
2. Nếu đơn hợp lệ và nằm trong hạn mức, hệ thống tự động cho phép bước tiếp theo.
3. Nếu vượt hạn mức hoặc có khoản nợ quá hạn theo quy tắc, đơn chuyển sang trạng thái **Credit Hold** và gửi yêu cầu đến vai trò tài chính có thẩm quyền.
4. Tài chính có thể duyệt, từ chối hoặc yêu cầu bổ sung thông tin; mọi quyết định có lý do và audit trail.
5. Kho chỉ nhận lệnh soạn/xuất khi đơn đạt trạng thái được phép; nếu đơn thay đổi sau khi soạn, ERP yêu cầu xác nhận lại theo rule.
6. Nếu nguồn công nợ không sẵn sàng hoặc dữ liệu quá cũ, hệ thống không tự coi là đủ điều kiện; xử lý theo cơ chế lỗi/ngoại lệ đã duyệt.

Phương án này giữ mục tiêu tốc độ cho đơn bình thường, kiểm soát tín dụng với đơn rủi ro và xác định rõ điểm bắt đầu trách nhiệm của kho.

### 9.4. Kịch bản UAT cần kiểm tra

| Kịch bản | Kết quả mong đợi |
|---|---|
| Đơn dưới hạn mức, không nợ quá hạn. | Không cần duyệt thủ công ngoài các phê duyệt thông thường; được chuyển đến kho. |
| Đơn vượt hạn mức. | Bị Credit Hold; kho không được xuất trước khi có phê duyệt hợp lệ. |
| Tài chính từ chối. | Đơn giữ trạng thái bị chặn, người bán nhận lý do và không thể lách bằng quyền thông thường. |
| Tài chính duyệt ngoại lệ. | Lưu người duyệt, thời gian, căn cứ và phạm vi ngoại lệ. |
| Dữ liệu công nợ không đồng bộ. | Hiển thị lỗi/độ mới dữ liệu; không tự động bỏ kiểm soát. |
| Đơn thay đổi sau khi kho bắt đầu soạn. | Đơn quay về trạng thái cần kiểm tra/duyệt lại theo rule; kho thấy phiên bản mới. |
| Người dùng không có quyền cố giải phóng Credit Hold. | Hệ thống từ chối và ghi log. |

### 9.5. Quyết định và theo dõi

Chủ quy trình bán hàng, tài chính và kho xác nhận luồng; chủ dữ liệu xác nhận nguồn công nợ; CNTT/kiến trúc sư xác nhận tích hợp; kiểm soát nội bộ xác nhận vai trò và log. Nếu quy tắc này đã nằm trong yêu cầu gốc, đội triển khai thực hiện theo baseline. Nếu là thay đổi mới sau khi thiết kế đã ký, cần CR và phê duyệt tác động.

Sau go-live, đo thời gian từ đơn hợp lệ đến lúc kho nhận lệnh, tỷ lệ đơn bị Credit Hold, thời gian xử lý ngoại lệ, tỷ lệ giao hàng bị dừng do dữ liệu lỗi và số trường hợp giải phóng hold trái quyền. Nếu thời gian duyệt tăng, cần xem nguyên nhân là quy tắc quá chặt, dữ liệu công nợ chậm hay thiếu nhân sự tài chính; không tự động bỏ bước kiểm soát.

## 10. Những mâu thuẫn phổ biến trong các quy trình ERP khác

| Quy trình | Mâu thuẫn điển hình | Hướng phân tích |
|---|---|---|
| **Procure-to-Pay** | Mua hàng muốn tạo đơn nhanh; tài chính yêu cầu kiểm tra ngân sách; kho chỉ nhận hàng theo đơn được duyệt. | Quy tắc ngân sách theo ngưỡng, danh mục hàng, phê duyệt và đối chiếu đơn mua–nhận hàng–hóa đơn. |
| **Kho và tồn kho** | Sản xuất muốn xuất vật tư nhanh; kho yêu cầu lệnh xuất và truy xuất lô. | Phân loại vật tư, kiểm soát chất lượng, điểm cấp phát, dữ liệu lô và quy trình ngoại lệ. |
| **Record-to-Report** | Các đơn vị muốn tự chọn tài khoản; tài chính tập đoàn muốn hệ thống tài khoản chung. | Chart of Accounts chuẩn, mapping tài khoản địa phương, quyền tạo/sửa và đối soát hợp nhất. |
| **Nhân sự và tiền lương** | Quản lý muốn xem dữ liệu nhân sự rộng; HR/Privacy yêu cầu hạn chế dữ liệu nhạy cảm. | Vai trò theo mục đích, phạm vi dữ liệu, nguyên tắc tối thiểu, audit và yêu cầu pháp lý. |
| **Bán hàng và giá** | Bán hàng muốn giảm giá linh hoạt; tài chính yêu cầu kiểm soát biên lợi nhuận và phê duyệt. | Ma trận giá/chiết khấu, ngưỡng, lý do, quyền duyệt và theo dõi ngoại lệ. |
| **Đa pháp nhân** | Đơn vị muốn giữ quy trình riêng; tập đoàn cần báo cáo và kiểm soát chung. | Lõi chung, biến thể có căn cứ, dữ liệu chuẩn, localization và trách nhiệm phê duyệt. |
| **Tích hợp** | Bộ phận muốn dữ liệu tức thời; hệ thống nguồn chỉ hỗ trợ batch hoặc giới hạn API. | Phân tích độ trễ chấp nhận được, sự kiện quan trọng, đồng bộ bù, retry và đối soát. |

## 11. Theo dõi hiệu quả xử lý mâu thuẫn

Không chỉ đo số conflict case đã đóng. Cần đánh giá quyết định có được đưa ra đúng lúc, giảm làm lại và tạo ra giải pháp ổn định hay không.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Thời gian xử lý trung bình | Tổng thời gian từ ghi nhận đến quyết định / số conflict case đã quyết định. | Phát hiện điểm nghẽn phê duyệt; cần tách theo mức độ phức tạp. |
| Tỷ lệ conflict tồn quá hạn | Số case quá hạn / tổng case đang mở. | Nhận diện mâu thuẫn làm chậm thiết kế hoặc kiểm thử. |
| Tỷ lệ phải mở lại | Case đã đóng nhưng phải mở lại / tổng case đã đóng. | Đánh giá chất lượng phân tích và tính ổn định quyết định. |
| Tỷ lệ có đủ truy vết | Case có đủ căn cứ, quyết định, người ký và test evidence / tổng case đã đóng. | Đánh giá khả năng kiểm toán và bàn giao. |
| Số CR phát sinh do quyết định muộn | CR có nguyên nhân từ mâu thuẫn chưa giải quyết đúng hạn. | Đo chi phí và tác động của việc trì hoãn quyết định. |
| Tỷ lệ lỗi UAT do yêu cầu mâu thuẫn | Lỗi do rule hoặc diễn giải chưa thống nhất / tổng lỗi UAT. | Đánh giá hiệu quả kiểm soát yêu cầu trước cấu hình. |
| Tỷ lệ biến thể được quản trị | Biến thể có căn cứ, chủ sở hữu, phiên bản và kiểm thử / tổng biến thể đang dùng. | Kiểm soát phân mảnh quy trình. |

KPI cần có baseline và mục tiêu thực tế. Không khuyến khích đóng case nhanh bằng cách phân loại lại hoặc chuyển trạng thái sang “resolved” khi chưa có quyết định. Chất lượng giải quyết quan trọng hơn số lượng đóng.

## 12. Các sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Cho rằng phòng ban có chức danh cao hơn luôn đúng. | Bỏ qua mục tiêu đầu cuối, dữ liệu và kiểm soát. | Dùng căn cứ, thẩm quyền và tiêu chí chung; ghi rõ ai có quyền quyết định. |
| Chỉ mời hai bên tranh luận mà không có chủ quy trình. | Mỗi bên bảo vệ chỉ tiêu riêng, không ai chịu trách nhiệm toàn luồng. | Có process owner điều phối và xác nhận kết quả đầu cuối. |
| Giải quyết theo màn hình hoặc yêu cầu chức năng đơn lẻ. | Bỏ sót tích hợp, dữ liệu, quyền, báo cáo và quy trình phía sau. | Phân tích tác động xuyên quy trình và kiểm thử đầu-cuối. |
| Coi mọi khác biệt địa phương là bắt buộc. | Phân mảnh cấu hình và tăng chi phí bảo trì. | Yêu cầu căn cứ, điều kiện kích hoạt và người phê duyệt. |
| Ép chuẩn hóa mà không kiểm tra nghĩa vụ địa phương. | Rủi ro tuân thủ và kiểm soát. | Xác nhận chuyên môn pháp lý/thuế/kế toán và quản lý biến thể. |
| Dùng họp để tạo đồng thuận giả. | Các bên rời cuộc họp với cách hiểu khác nhau. | Ghi decision log, phạm vi, điều kiện và người ký. |
| Để đối tác tự quyết thay doanh nghiệp. | Mất quyền sở hữu chính sách và phát sinh tranh chấp. | Đối tác tư vấn phương án; chủ nghiệp vụ và cấp có thẩm quyền quyết định. |
| Đưa yêu cầu mâu thuẫn thẳng vào cấu hình rồi sửa sau. | Rework, lỗi UAT và tăng chi phí. | Có cổng làm rõ và giải quyết trước khi baseline thiết kế được chốt. |
| Không kiểm tra lại quyết định sau triển khai. | Quy tắc không đạt mục tiêu hoặc tạo tác dụng phụ. | Theo dõi KPI, lỗi, ngoại lệ và rà soát quyết định theo chu kỳ. |

## 13. Checklist và bài tập áp dụng

### 13.1. Checklist xử lý một conflict case

- [ ] Mỗi yêu cầu có mã, nguồn, người đề xuất, phạm vi và phiên bản.
- [ ] Tình huống xung đột được mô tả bằng cùng điều kiện và dữ liệu.
- [ ] Đã phân biệt mâu thuẫn thật, yêu cầu chưa rõ, defect và CR.
- [ ] Baseline, hợp đồng, chính sách và quy định áp dụng đã được kiểm tra.
- [ ] Chủ quy trình và các bên chịu tác động đã được xác định.
- [ ] Tác động đến quy trình, dữ liệu, quyền, tích hợp, kiểm thử, lịch, chi phí và vận hành đã được phân tích.
- [ ] Có nhiều phương án cùng đánh giá lợi ích, hạn chế và rủi ro.
- [ ] Các yêu cầu bắt buộc/hard gate được xử lý riêng, không bù bằng điểm tổng.
- [ ] Người có thẩm quyền đã ra quyết định; lý do và điều kiện được ghi nhận.
- [ ] Yêu cầu, thiết kế, CR, test case và baseline được cập nhật, có truy vết.
- [ ] Các bên liên quan được thông báo và xác nhận hiểu quyết định.
- [ ] Kết quả được kiểm thử; tồn đọng có chủ sở hữu, hạn và trạng thái rõ.

### 13.2. Tình huống bài tập

Trong dự án ERP cho một doanh nghiệp có hai pháp nhân, bộ phận mua hàng muốn tất cả đơn mua dưới 20 triệu đồng được tự động phát hành để rút ngắn thời gian. Tài chính yêu cầu mọi đơn mua phải được kiểm tra ngân sách trước khi phát hành. Đơn vị nhà máy cho biết một số vật tư bảo trì khẩn cấp cần mua ngoài giờ, không thể chờ người duyệt vào ngày làm việc tiếp theo. CNTT xác nhận ERP có thể cấu hình ngưỡng và luồng duyệt, nhưng nguồn dữ liệu ngân sách chỉ cập nhật theo batch mỗi 30 phút.

Hãy trả lời:

1. Có bao nhiêu loại mâu thuẫn hoặc yêu cầu chưa rõ trong tình huống? Cần hỏi thêm dữ liệu gì?
2. Điều kiện nào là kiểm soát bắt buộc cần xác nhận với tài chính/kiểm soát nội bộ?
3. Có thể thiết kế một quy tắc chung với nhánh mua khẩn cấp không? Điều kiện kích hoạt và kiểm soát bù trừ cần có là gì?
4. Độ trễ batch 30 phút ảnh hưởng quyết định ra sao? Cần kiểm tra những trường hợp dữ liệu ngân sách cũ hoặc giao dịch đồng thời?
5. Ai cần tham gia workshop và ai có quyền phê duyệt ngoại lệ?
6. Nêu các kịch bản SIT/UAT để chứng minh phương án được chọn.

### 13.3. Gợi ý tự đối chiếu

1. Có mâu thuẫn giữa tốc độ mua hàng và kiểm soát ngân sách; khác biệt giữa giao dịch thông thường và mua khẩn cấp; đồng thời có vấn đề về độ mới dữ liệu. Cần hỏi định nghĩa “dưới 20 triệu” (trước/sau thuế, theo đơn hay theo nhà cung cấp), loại vật tư, mức ngân sách, người có quyền, giờ khẩn cấp và thời gian chấp nhận.
2. Tài chính và kiểm soát nội bộ phải xác nhận chính sách ngân sách, hạn mức, người được phép ngoại lệ, bằng chứng bắt buộc và yêu cầu phân tách người yêu cầu–người duyệt–người nhận hàng.
3. Có thể dùng luồng chuẩn kiểm tra ngân sách và phê duyệt theo ngưỡng; nhánh khẩn cấp chỉ kích hoạt khi đạt điều kiện định nghĩa, có người được ủy quyền, giới hạn giá trị/phạm vi, lý do, log và hậu kiểm trong thời hạn. Không tự mặc định “khẩn cấp” là được bỏ mọi kiểm soát.
4. Batch 30 phút có thể khiến quyết định dựa trên ngân sách chưa cập nhật. Cần xác định dữ liệu nào được coi là đủ mới, cơ chế khóa/giữ ngân sách hoặc kiểm tra lại trước phát hành, xử lý giao dịch đồng thời và cảnh báo khi không đồng bộ. Nếu không bảo đảm kiểm soát, phải giữ đơn hoặc dùng quy trình ngoại lệ được duyệt.
5. Mua hàng, tài chính, nhà máy, chủ quy trình P2P, chủ dữ liệu ngân sách, CNTT/kiến trúc sư, kiểm soát nội bộ và PM/đối tác cần tham gia. Người có quyền chấp nhận ngoại lệ ngân sách và ký thay đổi phải theo ma trận thẩm quyền chính thức.
6. Kiểm thử đơn thông thường trong/ngoài ngưỡng; ngân sách đủ/thiếu; dữ liệu batch mới/cũ; nhiều đơn phát hành đồng thời; giao dịch ngoài giờ; người không có quyền; hậu kiểm; hủy/điều chỉnh; giao diện lỗi và retry.

**Điểm cần ghi nhớ:** Xử lý mâu thuẫn yêu cầu trong ERP đòi hỏi làm rõ mục tiêu và điều kiện của từng bên, xác minh baseline và ràng buộc, phân tích tác động xuyên quy trình, so sánh phương án và đưa quyết định đến đúng thẩm quyền. Quyết định chỉ có giá trị khi được ghi nhận, truy vết đến thiết kế và kiểm thử, sau đó được xác nhận bằng kết quả thực tế. Làm tốt bước này giúp doanh nghiệp giữ được chuẩn chung, đáp ứng nhu cầu địa phương và tránh đưa bất đồng chưa giải quyết vào cấu hình ERP.
