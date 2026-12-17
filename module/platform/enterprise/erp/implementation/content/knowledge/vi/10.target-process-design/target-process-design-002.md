# Chuẩn hóa toàn doanh nghiệp và quản lý biến thể cần thiết

## 1. Mục tiêu của chuẩn hóa quy trình đích khi triển khai ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp phải lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế, cấu hình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Để làm được điều đó, nhóm triển khai cần một mô hình quy trình đích (*To-Be process*) đủ thống nhất để các bộ phận cùng vận hành trên ERP, nhưng đủ linh hoạt để xử lý những khác biệt thực sự cần thiết.

**Chuẩn hóa toàn doanh nghiệp** là việc xác lập một tập quy tắc, bước xử lý, vai trò, dữ liệu, kiểm soát và chỉ số chung cho cùng một loại hoạt động ở các pháp nhân, chi nhánh, nhà máy hoặc kho. **Biến thể quy trình** (*process variant*) là một nhánh đã được định nghĩa của quy trình chuẩn, áp dụng cho một phạm vi và điều kiện cụ thể; biến thể có thể thêm, bỏ hoặc thay đổi một bước, vai trò, quy tắc hay chứng từ khi có lý do hợp lệ.

Ví dụ, quy trình bán hàng chung có thể thống nhất các bước **tạo đơn → kiểm tra hạn mức → xác nhận đơn → xuất hàng → lập hóa đơn → ghi nhận công nợ**. Tuy nhiên, nhóm hàng cần quản lý số lô và hạn dùng phải có thêm bước kiểm tra lô khi xuất kho; đơn xuất khẩu có thể cần bộ chứng từ và kiểm soát riêng. Hai trường hợp này không nhất thiết phải trở thành hai quy trình độc lập từ đầu đến cuối.

Điều cần đạt là một **quy trình lõi chung (*global core*) với những nhánh ngoại lệ được quản trị**, sao cho doanh nghiệp vẫn tổng hợp được dữ liệu, thực thi kiểm soát và bảo trì giải pháp hiệu quả.

### 1.1. Chuẩn hóa không đồng nghĩa mọi nơi phải xử lý giống hệt

| Cách hiểu | Hệ quả |
|---|---|
| Mỗi đơn vị tự giữ quy trình cũ vì “đặc thù”. | Dễ phát sinh nhiều phiên bản cấu hình, quy tắc phê duyệt, mã dữ liệu và báo cáo; chi phí vận hành tăng. |
| Ép mọi đơn vị dùng một đường đi bất kể quy định hoặc rủi ro. | Có thể bỏ sót nghĩa vụ pháp lý, yêu cầu kiểm soát đặc thù hoặc khác biệt sản phẩm thực sự. |
| Thiết kế phần lõi giống nhau, định nghĩa rõ điều kiện và cơ chế áp dụng biến thể. | Kết hợp được hiệu quả tiêu chuẩn hóa với tuân thủ và khả năng hỗ trợ nghiệp vụ. |

**Lợi ích kỳ vọng:** giảm thao tác không tạo giá trị, dùng chung thuật ngữ và dữ liệu, dễ kiểm thử và đào tạo, đo KPI xuyên đơn vị, tăng khả năng kiểm soát, thuận lợi khi mở thêm đơn vị hoặc nâng cấp ERP.

**Rủi ro cần cân nhắc:** nếu bỏ qua những khác biệt chính đáng, người dùng có thể lập bảng tính ngoài hệ thống, tạo bước duyệt thủ công hoặc sử dụng tài khoản sai vai trò để lách quy trình. Do đó, mức chuẩn hóa phải được đánh giá cùng hiệu lực kiểm soát và khả năng vận hành thực tế.

## 2. Phân biệt quy trình chuẩn, biến thể, ngoại lệ và lỗi

Các khái niệm dưới đây thường bị lẫn trong workshop thiết kế To-Be. Phân loại đúng giúp biết lúc nào cần sửa thiết kế, cấu hình, đào tạo hay mở yêu cầu thay đổi.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Quy trình chuẩn (*standard process*)** | Luồng mặc định, cùng điểm bắt đầu/kết thúc, trách nhiệm, dữ liệu, kiểm soát và kết quả đầu ra đã được duyệt. | Mọi đơn mua đều qua kiểm tra ngân sách, phê duyệt, nhận hàng và đối chiếu hóa đơn theo quy tắc chung. |
| **Biến thể được phê duyệt (*approved variant*)** | Nhánh xử lý ổn định, có điều kiện áp dụng và chủ sở hữu rõ ràng, thuộc kiến trúc quy trình To-Be. | Hàng có hạn sử dụng bắt buộc kiểm tra lô và hạn trước khi xuất kho. |
| **Ngoại lệ giao dịch (*transaction exception*)** | Một trường hợp cá biệt cần xử lý theo cơ chế ngoại lệ đã định nghĩa; không nhất thiết tạo quy trình mới. | Một đơn hàng bị giữ để xử lý thiếu hồ sơ, sau đó tiếp tục quy trình chung. |
| **Giải pháp tạm (*workaround*)** | Cách xử lý ngắn hạn khi hệ thống hoặc quy trình chưa đáp ứng; cần theo dõi hạn và rủi ro. | Đối soát bằng bảng tính trong thời gian sửa lỗi đồng bộ. |
| **Lỗi (*defect*)** | Hệ thống hoặc quy trình thực thi không đúng thiết kế/yêu cầu đã được phê duyệt. | Vai trò không có quyền vẫn duyệt được thanh toán. |
| **Change request (CR)** | Yêu cầu sửa đường cơ sở đã chốt về phạm vi, thiết kế, lịch, ngân sách hoặc tiêu chí nghiệm thu. | Sau khi ký thiết kế, đề nghị thêm một bước duyệt mới cho toàn bộ đơn hàng. |

Không gọi mọi trường hợp khác nhau là “đặc thù” để được giữ nguyên quy trình cũ. Ngược lại, không coi nghĩa vụ bắt buộc hoặc kiểm soát quan trọng chỉ là sự bất tiện cần loại bỏ.

### 2.1. Ba tầng chuẩn hóa

Thiết kế có thể được tổ chức thành ba tầng:

1. **Tầng doanh nghiệp:** nguyên tắc chung, quy trình lõi, từ điển dữ liệu, chuẩn vai trò, kiểm soát bắt buộc, KPI và cách quản trị phiên bản.
2. **Tầng nhóm hoạt động hoặc pháp nhân:** nhánh được duyệt theo sản phẩm, quốc gia, pháp nhân, kho, kênh bán hay loại giao dịch; phần khác biệt phải có điều kiện áp dụng kiểm chứng được.
3. **Tầng giao dịch:** các trường hợp sai lệch, thiếu dữ liệu, quá hạn hoặc cần xử lý ngoại lệ theo những quy tắc đã định nghĩa, có nhật ký và người phụ trách.

Nguyên tắc thiết kế là **chỉ tạo biến thể ở tầng cần thiết**, dùng lại toàn bộ các bước lõi còn phù hợp. Như vậy, một khác biệt ở bước lập hóa đơn không cần làm thay đổi cả quy trình tiếp nhận đơn hàng.

## 3. Thiết lập bộ quy trình chuẩn toàn doanh nghiệp

Để tránh xây To-Be từ sở thích của từng đơn vị, nhóm dự án phải có **bức tranh As-Is đáng tin cậy, mô hình quy trình chung và những nguyên tắc thiết kế đã được phê duyệt**.

### 3.1. Khảo sát As-Is theo cùng một mẫu

Thu thập dữ liệu từ chủ quy trình và người trực tiếp thực hiện ở từng đơn vị. Mỗi luồng cần ghi:

- Điểm bắt đầu và kết thúc; điều kiện kích hoạt giao dịch; kết quả đầu ra.
- Thứ tự bước, vai trò thực hiện, vai trò phê duyệt, thời gian chờ, thao tác ngoài hệ thống.
- Dữ liệu nhập và xuất, chứng từ, trường bắt buộc, hệ thống nguồn/đích.
- Kiểm soát kế toán, hạn mức, phân quyền, phân tách nhiệm vụ (*segregation of duties*, SoD), nhật ký kiểm toán.
- Khối lượng giao dịch, tỷ lệ lỗi, trường hợp ngoại lệ, biến động theo mùa hoặc theo sản phẩm.
- Yêu cầu pháp lý, tiêu chuẩn ngành, điều khoản hợp đồng hoặc đặc điểm khách hàng có thể giải thích khác biệt.

Nên kết hợp **phỏng vấn, quan sát giao dịch thực tế, tài liệu hiện hành và dữ liệu hệ thống**, vì mô tả “quy trình vẫn luôn như vậy” có thể khác cách làm hằng ngày. Khi so sánh chi nhánh, cần dùng cùng đơn vị đo: thời gian từ nhận yêu cầu hợp lệ đến phê duyệt, tỷ lệ hóa đơn phải sửa, số bước chuyển giao, v.v.

### 3.2. Thiết kế kiến trúc quy trình theo nhiều cấp

Một mô hình phân cấp giúp các bên nói về cùng một đối tượng:

| Cấp | Mô tả | Ví dụ |
|---|---|---|
| **L0 – Chuỗi giá trị** | Các nhóm hoạt động lớn trong doanh nghiệp. | Bán hàng, mua sắm, cung ứng, tài chính, nhân sự. |
| **L1 – Quy trình đầu cuối** | Luồng xuyên phòng ban từ nhu cầu đến kết quả. | Order-to-Cash (O2C), Procure-to-Pay (P2P), Record-to-Report (R2R). |
| **L2 – Nhóm quy trình** | Các phần chính của luồng đầu cuối. | Quản lý đơn bán, xuất kho, lập hóa đơn, thu tiền. |
| **L3 – Quy trình chi tiết** | Bước, điều kiện, vai trò, hệ thống và kiểm soát. | Phê duyệt đơn bán vượt hạn mức tín dụng. |
| **L4 – Hướng dẫn công việc** | Tác vụ vận hành cụ thể và cách sử dụng ERP. | Cách xem trạng thái đơn đang chờ duyệt, xử lý đơn bị trả lại. |

Tên cấp L0–L4 là một cách tổ chức tham khảo; doanh nghiệp có thể dùng tên khác nhưng phải giữ **mã và phân cấp ổn định**. Không trộn một bước thao tác màn hình với một quy trình đầu cuối trong cùng danh mục.

### 3.3. Chọn quy trình lõi bằng cách đặt các câu hỏi chung

Tại workshop To-Be, chủ quy trình cần thống nhất:

1. **Kết quả chung là gì?** Ví dụ mọi đơn bán hợp lệ phải được ghi nhận đầy đủ, được phê duyệt đúng quyền, đối soát và truy vết.
2. **Những bước nào tạo giá trị hoặc là kiểm soát bắt buộc?** Ví dụ duyệt hạn mức, đối chiếu đơn mua–nhận hàng–hóa đơn.
3. **Công việc nào chỉ tồn tại do hệ thống cũ hạn chế?** Ví dụ nhập lại cùng mã khách hàng vào ba hệ thống.
4. **ERP tiêu chuẩn đã hỗ trợ quy trình nào?** Có thể áp dụng trực tiếp hoặc cấu hình thay vì xây tùy biến?
5. **Khác biệt nào thay đổi bản chất nghiệp vụ hoặc tuân thủ?** Phải có bằng chứng về sản phẩm, pháp nhân, rủi ro, luật hoặc yêu cầu khách hàng.
6. **KPI chung đo ở điểm nào?** Mỗi đơn vị có thể dùng cùng định nghĩa tử số, mẫu số và thời điểm chốt số liệu không?

Sau đó thiết kế một *happy path* chuẩn, rồi bổ sung các nhánh lỗi và biến thể đã có căn cứ. Nếu chỉ vẽ tình huống lý tưởng mà bỏ qua trả lại, hủy, điều chỉnh, giao dịch đến muộn hoặc gửi lại tích hợp, quy trình đích sẽ không đủ để vận hành.

### 3.4. Luồng công việc từ As-Is đến To-Be được duyệt

~~~~mermaid
flowchart TD
    A[Thu thập As-Is theo mẫu chung] --> B[Chuẩn hóa thuật ngữ và mã quy trình]
    B --> C[Đề xuất luồng lõi To-Be]
    C --> D[So sánh từng đơn vị và ghi biến thể]
    D --> E{Biến thể có căn cứ?}
    E -- Không --> F[Thống nhất quay về quy trình lõi]
    E -- Có --> G[Đánh giá tác động và phương án đáp ứng]
    G --> H{Cấp thẩm quyền chấp thuận?}
    H -- Chưa --> I[Chỉnh sửa hoặc hoãn]
    I --> G
    H -- Có --> J[Đưa vào thiết kế To-Be có kiểm soát]
    F --> K[Kiểm thử đầu cuối và chốt baseline]
    J --> K
    K --> L[Đào tạo, cutover, đo KPI và cải tiến]
~~~~

**Đầu ra của bước thiết kế** gồm danh mục quy trình, sơ đồ có vai trò, nguyên tắc nghiệp vụ, ma trận biến thể, quyết định fit–gap, ánh xạ dữ liệu, yêu cầu phân quyền/tích hợp, tiêu chí kiểm thử và người ký xác nhận. Không chỉ giao cho nhóm lập trình một sơ đồ thiếu điều kiện và trách nhiệm.

## 4. Quy tắc quyết định: biến thể nào thật sự cần giữ?

Mỗi biến thể phải có **lý do, phạm vi, điều kiện kích hoạt, lợi ích và chi phí duy trì**, đồng thời không làm suy yếu các kiểm soát bắt buộc. Có thể nhóm lý do thành bốn loại:

| Nhóm lý do | Cách đánh giá | Ví dụ và hướng xử lý |
|---|---|---|
| **Pháp lý/quy định hoặc hợp đồng bắt buộc** | Yêu cầu viện dẫn căn cứ áp dụng, phạm vi pháp nhân/quốc gia, thời điểm hiệu lực và ý kiến người có trách nhiệm tuân thủ. | Chứng từ cho giao dịch xuất khẩu có yêu cầu riêng; duy trì nhánh được kiểm soát nếu thật sự áp dụng. |
| **Sản phẩm hoặc mô hình vận hành khác biệt** | Chứng minh bước chung không đảm bảo chất lượng, an toàn, truy xuất hoặc khả năng cung ứng. | Hàng có lô/hạn sử dụng cần kiểm tra khi xuất kho; cho phép bước riêng theo nhóm SKU. |
| **Kiểm soát rủi ro hoặc hiệu quả đo được** | So sánh mức rủi ro, lợi ích, thể tích giao dịch và chi phí của giải pháp chung hoặc cấu hình điều kiện. | Đơn có giá trị cao cần cấp phê duyệt bổ sung; ưu tiên quy tắc ngưỡng chung thay vì quy trình thủ công cho một chi nhánh. |
| **Thói quen, lịch sử hoặc sở thích cục bộ** | Hỏi có nghĩa vụ, đặc điểm giao dịch hoặc lợi ích đáng kể nào được chứng minh không. | Một chi nhánh giữ biểu mẫu Excel vì quen; thường cần quản lý thay đổi và đào tạo, không tạo biến thể mới. |

Một lý do hợp lệ **không tự động đồng nghĩa với việc phải tùy biến phần mềm**. Đáp ứng có thể chỉ cần một quy tắc cấu hình, mẫu chứng từ, vai trò khác nhau hoặc cơ chế tích hợp thích hợp.

### 4.1. Năm cổng sàng lọc biến thể

**Cổng 1 – Tính bắt buộc:** Có quy định, chính sách kiểm soát, hợp đồng, an toàn hoặc đặc thù sản phẩm được chứng minh không? Nếu có yêu cầu bắt buộc, loại bỏ biến thể chỉ khi thiết kế chuẩn khác đã đáp ứng tương đương.

**Cổng 2 – Khả năng hợp nhất:** Có thể điều chỉnh chính sách chung hoặc định nghĩa một quy tắc tham số hóa để đáp ứng nhiều đơn vị không? Ví dụ dùng mức ngưỡng duyệt theo giá trị đơn, thay vì sao chép toàn bộ quy trình cho từng chi nhánh.

**Cổng 3 – Khả năng đáp ứng của ERP:** Có thể cấu hình chuẩn và dùng cùng luồng dữ liệu hay phải tùy biến? Cần đánh giá khả năng nâng cấp, bảo trì, bảo mật và hỗ trợ nhà cung cấp.

**Cổng 4 – Lợi ích so với tổng chi phí:** Khác biệt tạo ra lợi ích/giảm rủi ro nào, áp dụng bao nhiêu giao dịch, khiến phát sinh bao nhiêu công cấu hình, tích hợp, đào tạo và vận hành? Đặt ra giả định rõ nếu chưa thể tính lợi ích tiền.

**Cổng 5 – Khả năng kiểm soát và quản trị:** Có người sở hữu, kiểm thử, đo KPI, ghi log, cách chuyển đổi và lộ trình xem xét lại biến thể không?

Kết quả đánh giá nên là một trong bốn quyết định:

- **Áp dụng chuẩn:** Bỏ khác biệt không đủ căn cứ; chuẩn hóa quy trình, vai trò và dữ liệu.
- **Chấp nhận biến thể có kiểm soát:** Định nghĩa điều kiện áp dụng, cấu hình/giải pháp, chủ sở hữu, kiểm thử và thời điểm rà soát.
- **Giải pháp chuyển tiếp có thời hạn:** Có thể vận hành tạm theo ngoại lệ đã duyệt, đồng thời ghi rõ rủi ro, kiểm soát bù trừ và ngày hết hiệu lực.
- **Hoãn/chưa quyết định:** Chưa đủ bằng chứng, còn vướng tác động hoặc ngân sách; không tự triển khai ngoài baseline.

### 4.2. Mẫu hồ sơ đề xuất và quyết định biến thể

| Trường | Cần ghi rõ |
|---|---|
| Mã quy trình và mã biến thể | Ví dụ O2C-02 / VAR-O2C-02-01, phiên bản và ngày tạo. |
| Chủ sở hữu | Người đề xuất, chủ quy trình toàn doanh nghiệp, đơn vị áp dụng, người phê duyệt. |
| Luồng chuẩn tham chiếu | Phiên bản To-Be và các bước chuẩn còn được giữ. |
| Khác biệt cụ thể | Bước/rule/vai trò/chứng từ nào khác, dữ liệu nào được sử dụng. |
| Điều kiện kích hoạt | Pháp nhân, kho, loại SKU, quốc gia, ngưỡng tiền, kênh, hợp đồng, thời điểm hiệu lực. |
| Căn cứ và lợi ích | Chính sách, rủi ro, yêu cầu kiểm soát, số liệu giao dịch, quy định liên quan. |
| Phương án được cân nhắc | Làm theo chuẩn; cấu hình tham số; biến thể; giải pháp tạm; chuyển giai đoạn. |
| Tác động | Cấu hình, tích hợp, dữ liệu, quyền, báo cáo, kiểm thử, chi phí, lịch và hỗ trợ. |
| Quyết định và hiệu lực | Chấp thuận/từ chối/hoãn, lý do, người ký, mốc xem xét lại và ngày hết hiệu lực nếu có. |
| Bằng chứng vận hành | Ca UAT, kết quả đối soát, log và KPI để phát hiện dùng sai biến thể. |

**Không được dùng trường “đặc thù địa phương” không có lý giải và bằng chứng làm cơ sở thiết kế.** Khi có căn cứ pháp lý, nên để bộ phận phụ trách tuân thủ xác nhận nội dung và phạm vi áp dụng thay vì chỉ dựa trên suy đoán của đối tác ERP.

## 5. Biểu diễn biến thể trong tài liệu To-Be

Mỗi quy trình To-Be cần **một đường đi chung dễ đọc** và **các nhánh với điều kiện rõ**, không sao chép hàng chục sơ đồ chỉ khác một ô phê duyệt. Có thể mô tả ở mức BPMN với luồng công việc, điểm quyết định, trạng thái và vai trò (swimlane), sau đó ánh xạ sang cấu hình ERP.

### 5.1. Mô hình ví dụ cho bán hàng

~~~~mermaid
flowchart TD
    A[Tiếp nhận đơn bán] --> B[Kiểm tra khách hàng, hạn mức và giá]
    B --> C{Đơn hợp lệ?}
    C -- Không --> D[Giữ đơn, thông báo và xử lý ngoại lệ]
    D --> B
    C -- Có --> E{SKU yêu cầu kiểm soát lô và hạn dùng?}
    E -- Có --> F[Kiểm tra lô, hạn và điều kiện xuất]
    E -- Không --> G[Phê duyệt đơn theo ngưỡng]
    F --> G
    G --> H{Đủ phê duyệt?}
    H -- Không --> I[Chờ phê duyệt hoặc trả lại]
    I --> G
    H -- Có --> J[Đặt hàng và xuất kho]
    J --> K{Giao dịch cần chứng từ bổ sung?}
    K -- Có --> L[Tạo và kiểm tra bộ chứng từ riêng]
    K -- Không --> M[Lập hóa đơn, ghi công nợ]
    L --> M
    M --> N[Đối soát và kết thúc]
~~~~

Sơ đồ giúp phân biệt **bước lõi** và **bước kích hoạt theo điều kiện**. Khi biến thể liên quan hệ thống ngoài ERP, sơ đồ còn phải mô tả điểm đồng bộ và hành vi khi giao diện lỗi.

### 5.2. Viết business rule có thể cấu hình và kiểm thử

Ví dụ mô tả bằng bảng quy tắc:

| Mã quy tắc | Điều kiện | Hành động hệ thống | Người/nguồn xác nhận |
|---|---|---|---|
| BR-O2C-01 | Đơn thuộc trạng thái cần kiểm tra tín dụng. | Đọc hạn mức và công nợ theo nguồn, thời điểm và quy tắc tính đã duyệt. | Chủ quy trình bán hàng và tài chính. |
| BR-O2C-02 | Đơn vượt ngưỡng tín dụng. | Chặn bước xuất kho, yêu cầu vai trò có thẩm quyền duyệt. | Chủ quy trình và kiểm soát nội bộ. |
| BR-O2C-03 | Dòng hàng thuộc nhóm kiểm soát lô/hạn dùng. | Bắt buộc chọn lô hợp lệ, kiểm tra hạn và ghi dấu vết xuất. | Chủ quy trình kho/chất lượng. |
| BR-O2C-04 | Đơn thuộc nhóm giao dịch cần chứng từ bổ sung. | Tạo danh sách chứng từ bắt buộc theo loại giao dịch trước khi hoàn tất. | Chủ quy trình và bộ phận phụ trách tuân thủ. |

Đối với mỗi rule cần chốt: **tên trường dữ liệu**, nơi chứa, thời điểm đánh giá, phạm vi áp dụng, giá trị thiếu thì xử lý ra sao, vai trò có thể thay đổi tham số và nhật ký được lưu ở đâu. Nếu một đơn vừa có hàng quản lý lô vừa cần chứng từ bổ sung, hệ thống phải xử lý **cả hai điều kiện**, không bỏ qua một nhánh vì sơ đồ quá đơn giản.

### 5.3. Thứ tự ưu tiên giải pháp

Khi đã phê duyệt biến thể, thường nên xem xét theo thứ tự:

1. **Dùng quy trình chuẩn của ERP** và thống nhất cách làm nghiệp vụ nếu đáp ứng nhu cầu.
2. **Cấu hình theo tham số**: công ty, tổ chức bán hàng, kho, nhóm mặt hàng, loại giao dịch, ngưỡng, vai trò, mẫu chứng từ.
3. **Dùng extension/tích hợp theo cơ chế được ERP hỗ trợ** khi bắt buộc phải mở rộng; thiết kế rõ giao diện và cách nâng cấp.
4. **Tùy biến sâu** chỉ khi có căn cứ, ước tính vòng đời, kiểm soát thay đổi và phê duyệt tác động phù hợp.

Thứ tự này là nguyên tắc đánh giá, không phải lệnh cấm tùy biến. Trong một số trường hợp, yêu cầu bắt buộc hoặc cách vận hành đặc thù có thể cần mở rộng. Khi đó phải ghi rõ **vì sao cấu hình chuẩn không đủ** và ai chịu trách nhiệm kiểm thử khi nâng cấp.

## 6. Quản trị biến thể qua vai trò và thẩm quyền

Một quy trình chung dễ bị phân mảnh nếu mỗi đơn vị được tự sửa. Doanh nghiệp cần một **chủ sở hữu quy trình đầu cuối (*global process owner*)** và cơ chế ra quyết định khi các đơn vị bất đồng về thiết kế.

| Vai trò | Trách nhiệm |
|---|---|
| **Global process owner** | Sở hữu mục tiêu và luồng chuẩn, xem xét lợi ích/rủi ro, đề xuất hoặc xác nhận biến thể hợp lệ. |
| **Local process owner/key user** | Cung cấp tình huống thực tế, căn cứ khác biệt, dữ liệu khối lượng; kiểm thử và chấp nhận quy trình áp dụng tại đơn vị. |
| **Process architect/BA** | Duy trì kiến trúc L0–L4, sơ đồ As-Is/To-Be, danh mục business rule, ma trận biến thể và truy vết yêu cầu. |
| **ERP solution architect/đối tác triển khai** | Đánh giá fit–gap, cấu hình/extension, phụ thuộc kỹ thuật, khả năng nâng cấp, khối lượng công và giới hạn giải pháp. |
| **Chủ dữ liệu và nhóm tích hợp** | Chuẩn hóa mã và thuộc tính, đánh giá nguồn dữ liệu, mapping và đối soát giao dịch liên hệ thống. |
| **Kiểm soát nội bộ, an toàn thông tin, tuân thủ** | Xác nhận phân quyền, SoD, log, kiểm soát và yêu cầu bắt buộc theo thẩm quyền. |
| **PMO/ban thiết kế hoặc CCB** | Theo dõi quyết định, tác động lịch–ngân sách, phê duyệt theo ma trận thẩm quyền, quản lý phiên bản baseline. |
| **IT vận hành và hỗ trợ** | Xác nhận khả năng giám sát, xử lý lỗi, bảo trì tham số/extension và hỗ trợ sau go-live. |

**Nguyên tắc phân quyền:** Người đề xuất không tự duyệt biến thể của mình. Chủ quy trình xác nhận tính hợp lý nghiệp vụ; nhóm kiểm soát xác nhận các ràng buộc liên quan; người có thẩm quyền được chỉ định mới duyệt phát sinh ngân sách và thay đổi mốc. Đối tác cung cấp phương án cùng ước tính nhưng không đơn phương quyết định chuẩn nghiệp vụ của doanh nghiệp.

### 6.1. Khi nào cần CR?

Trước khi chốt baseline To-Be, biến thể đang trong quá trình xem xét là một **quyết định thiết kế**. Khi baseline đã được ký và biến thể mới hoặc thay đổi lớn làm tăng phạm vi, chi phí, lịch, nguồn lực hay tiêu chí nghiệm thu, cần tuân thủ **quy trình change request** đã được dự án thống nhất.

Ngay cả thay đổi không phát sinh phí cũng cần đánh giá và phê duyệt phù hợp nếu làm đổi quyền, hạch toán hoặc kiểm soát. Một đề nghị “chỉ đổi cấu hình” có thể tác động đến nhiều nơi; không được bỏ qua vì không có dòng chi phí phát triển.

### 6.2. Quản lý vòng đời biến thể

Một biến thể có thể đi qua các trạng thái:

~~~~text
Đề xuất → Đang phân tích → Được duyệt / Bị từ chối / Hoãn
         → Đã thiết kế → Đã kiểm thử → Đang áp dụng
         → Đánh giá định kỳ → Giữ / Hợp nhất / Ngừng áp dụng
~~~~

Danh mục biến thể phải gắn **phiên bản và thời điểm hiệu lực**. Khi thay đổi luật, cấu hình ERP hoặc mô hình kinh doanh, chủ quy trình cần rà soát xem biến thể còn cần không. Một ngoại lệ tạm đã hết hạn cần được đóng, gia hạn có phê duyệt hoặc chuyển thành biến thể chính thức sau đánh giá; không để tồn tại vô thời hạn.

## 7. Chuẩn hóa xuyên quy trình, dữ liệu, tích hợp và kiểm soát

Đây là phần đặc biệt quan trọng của ERP: cùng một danh mục hoặc giao dịch được nhiều bộ phận dùng, vì vậy khác biệt cục bộ có thể lan sang kế toán, báo cáo và vận hành chung.

### 7.1. Dữ liệu chủ và định nghĩa chung

Nên chuẩn hóa ít nhất: mã khách hàng/nhà cung cấp/vật tư, đơn vị đo, danh mục tổ chức, loại chứng từ, trạng thái giao dịch, hệ thống tài khoản và nguyên tắc ánh xạ báo cáo. Mỗi đối tượng cần có **chủ sở hữu dữ liệu** và cơ chế quản lý thay đổi.

Ví dụ, kho A dùng “thùng” còn kho B dùng “cái” không nhất thiết yêu cầu hai loại vật tư khác nhau. Cần thiết lập đơn vị đo chuẩn và hệ số chuyển đổi đã duyệt, đồng thời thử quy tắc làm tròn, phân bổ tồn kho và giá vốn. Nếu đơn vị đo được đổi, các báo cáo tồn kho phải vẫn tổng hợp trên một đơn vị chuẩn.

Quy trình chuẩn hóa dữ liệu đi liền với **di chuyển và đối soát**: xác định nguồn chuẩn, làm sạch các mã trùng, chuyển đổi dữ liệu, so sánh số lượng/số dư trước–sau và lập bằng chứng đối soát. Không thể cam kết “một quy trình chuẩn” nếu mã trạng thái và định nghĩa dữ liệu khác nhau giữa các pháp nhân mà không có ánh xạ chính thức.

### 7.2. Quyền hạn và kiểm soát chung, ngoại lệ theo rủi ro

Nên có bộ vai trò chuẩn theo **nhiệm vụ**, sau đó gán phạm vi tổ chức theo nhà máy, kho, pháp nhân hoặc vùng dữ liệu; bổ sung vai trò đặc thù chỉ khi nhiệm vụ thực sự khác nhau. Thử SoD để tránh một cá nhân vừa tạo nhà cung cấp, vừa sửa thông tin thanh toán, vừa phê duyệt thanh toán mà không có kiểm soát bù trừ.

Một bước phê duyệt khác nhau phải thể hiện bằng **quy tắc ngưỡng, người duyệt, ủy quyền, cơ chế từ chối và audit trail**. Không chấp nhận việc người dùng xuất chứng từ rồi “ký ngoài hệ thống” mà không định nghĩa bằng chứng và cách kiểm soát trạng thái.

### 7.3. Tích hợp với các hệ thống không đồng nhất

Hai kho có thể dùng đối tác vận chuyển khác nhau, nhưng quy trình doanh nghiệp vẫn có thể có trạng thái chung: **Đã tạo vận đơn → Đã bàn giao → Đã giao/Thất bại → Đã đối soát cước**. Khác biệt API được xử lý ở lớp kết nối và mapping thay vì tạo hai định nghĩa “đã giao hàng” không thể tổng hợp.

Giao diện cần nêu rõ: định nghĩa sự kiện, hệ thống nguồn, khóa định danh, retry, xử lý giao dịch trùng, thông báo lỗi, độ trễ và quy tắc đối soát. Khi dùng biến thể, phải xác định **trường dữ liệu nào kích hoạt biến thể** và nguồn nào chịu trách nhiệm cập nhật.

### 7.4. Báo cáo quản trị chung

Doanh nghiệp cần KPI so sánh được giữa các đơn vị dù có biến thể. Ví dụ thời gian xử lý đơn bán tính từ **đơn hợp lệ được nhận** đến **bàn giao cho vận chuyển**; nếu có hàng cần kiểm tra chất lượng, báo cáo có thể tách nguyên nhân kéo dài, nhưng không được tùy ý đổi điểm bắt đầu ở từng chi nhánh.

Mỗi báo cáo nên ghi: định nghĩa chỉ số, đơn vị đo, cửa sổ thời gian, tử số/mẫu số, nguồn dữ liệu, mức phân tách theo pháp nhân/kho/nhóm biến thể và quy tắc ngoại lệ. Các chỉ số cùng tên nhưng khác định nghĩa **không dùng để xếp hạng đơn vị** khi chưa chuẩn hóa lại.

## 8. Đo lường mức chuẩn hóa và chất lượng quản lý biến thể

Không nên chỉ đếm số biến thể ít đi để kết luận thành công: một doanh nghiệp bỏ mất nhánh tuân thủ bắt buộc có thể có số biến thể thấp nhưng rủi ro cao hơn. Cần đo **mức áp dụng lõi chung, tỷ lệ dùng sai nhánh, chất lượng dữ liệu, hiệu quả nghiệp vụ và chi phí vận hành**.

| Nhóm KPI | Cách tính hoặc diễn giải | Lưu ý |
|---|---|---|
| **Tỷ lệ giao dịch dùng lõi chuẩn** | Số giao dịch thuộc phạm vi đi qua các bước lõi/ tổng giao dịch thuộc phạm vi trong kỳ. | Biến thể hợp lệ vẫn được tính nếu giữ đúng lõi chuẩn. |
| **Tỷ lệ giao dịch đi theo luồng mặc định** | Số giao dịch không kích hoạt nhánh riêng/ tổng giao dịch thuộc phạm vi. | Dùng để hiểu cơ cấu nghiệp vụ, không coi mọi nhánh hợp lệ là lỗi. |
| **Số biến thể đang áp dụng** | Đếm mã biến thể được phê duyệt, chưa hết hiệu lực. | Phân tách theo quy trình, loại căn cứ và đơn vị. |
| **Tỷ lệ giao dịch đi sai biến thể** | Số giao dịch xử lý nhầm nhánh hoặc dùng nhánh chưa duyệt/ tổng giao dịch thuộc phạm vi. | Cần quy tắc xác định sai nhánh và log đủ để kiểm tra. |
| **Hiệu quả quy trình** | Thời gian chu kỳ, số lần làm lại, tỷ lệ xử lý thẳng, lỗi/phát sinh theo luồng. | So sánh baseline và theo khối lượng, độ khó giao dịch. |
| **Chất lượng dữ liệu/đối soát** | Tỷ lệ mã trùng/thiếu, giao dịch chưa đồng bộ, sai lệch số dư chưa giải thích. | Tách nhóm trọng yếu; không chỉ dùng trung bình. |
| **Chi phí duy trì biến thể** | Chi phí cấu hình, kiểm thử hồi quy, tài liệu, đào tạo, hỗ trợ và nâng cấp theo biến thể. | Ghi cả chi phí một lần và lặp lại nếu có số liệu. |

Một chỉ số mẫu:

\[
\text{Tỷ lệ sử dụng lõi chung (\%)}=
\frac{\text{Giao dịch thuộc phạm vi đi qua đầy đủ các bước lõi}}
{\text{Tổng giao dịch thuộc phạm vi trong kỳ}}\times100
\]

**Điều kiện:** Phải có định nghĩa “đi qua đầy đủ các bước lõi” và nguồn ghi nhận độc lập, kể cả giao dịch bị thực hiện ngoài ERP. Nếu chỉ lấy mẫu số từ các giao dịch đã ghi nhận trong ERP, tỷ lệ có thể bị thổi phồng.

### 8.1. Bộ tiêu chí nghiệm thu thiết kế To-Be tham khảo

| Mã | Điều kiện chấp nhận trước khi chốt thiết kế | Bằng chứng |
|---|---|---|
| T01 | Mỗi quy trình đầu cuối trọng yếu có chủ sở hữu, điểm bắt đầu/kết thúc và sơ đồ To-Be có vai trò. | Danh mục quy trình và sơ đồ được ký. |
| T02 | Mỗi biến thể cần giữ có mã, căn cứ, điều kiện áp dụng, quyết định và thời điểm hiệu lực. | Variant register và biên bản Design Authority. |
| T03 | Các business rule trọng yếu có nguồn dữ liệu, người chịu trách nhiệm và hành vi khi thiếu/lỗi dữ liệu. | Rule catalog và mẫu kịch bản thử. |
| T04 | Các luồng tích hợp, phân quyền, SoD và tác động đến kế toán/đối soát đã được kiểm tra. | Ma trận tác động, thiết kế giao diện và ma trận vai trò. |
| T05 | Có ca thử bao phủ lõi chung, từng biến thể, trường hợp giao thoa và luồng lỗi quan trọng. | Traceability matrix và kế hoạch SIT/UAT. |
| T06 | Không còn bất đồng thiết kế trọng yếu chưa có quyết định hoặc cơ chế xử lý được chấp thuận. | Decision log, issue log, hồ sơ phê duyệt. |

Các điều kiện này minh họa cách nghiệm thu **thiết kế**; go-live còn cần cấu hình hoạt động đúng, dữ liệu đối soát được, tích hợp và quyền được kiểm thử, người dùng sẵn sàng và các điều kiện cutover được đáp ứng.

## 9. Tình huống xuyên suốt: chuẩn hóa Order-to-Cash cho doanh nghiệp phân phối

### 9.1. Bối cảnh giả định

Một doanh nghiệp phân phối tại Việt Nam có **ba đơn vị kinh doanh A, B, C**, **hai kho**, đang sử dụng ba kiểu xử lý đơn bán khác nhau. Doanh nghiệp dự kiến triển khai O2C trên cùng hệ thống ERP để kiểm soát hạn mức, giao hàng, hóa đơn, công nợ và báo cáo hợp nhất. Mỗi tháng doanh nghiệp có **1.000 đơn bán thuộc phạm vi**, giả định chia thành ba nhóm **không trùng nhau**:

- **700 đơn thông thường**, không cần nhánh riêng.
- **200 đơn thuộc nhóm hàng quản lý số lô và hạn dùng**, cần xác nhận lô/hạn khi xuất kho.
- **100 đơn có yêu cầu bộ chứng từ xuất khẩu riêng** theo thị trường và điều khoản giao dịch đã được đơn vị phụ trách kiểm tra.

Mục tiêu thiết kế là dùng một luồng chuẩn O2C từ nhận đơn hợp lệ đến đối soát công nợ. Hai nhánh riêng được kích hoạt bằng **nhóm SKU** và **loại giao dịch/điều kiện xuất khẩu** thay vì dựa vào tên chi nhánh. Quy tắc này vẫn dùng được nếu sau này đơn vị A cũng bán nhóm hàng có hạn sử dụng.

### 9.2. Đề nghị biến thể của các đơn vị

| Mã đề nghị | Khác biệt hiện tại | Kiểm tra căn cứ | Quyết định thiết kế minh họa |
|---|---|---|---|
| VAR-01 | Kho xử lý hàng có lô/hạn dùng cần thêm bước kiểm tra và lưu lô xuất. | Có yêu cầu truy xuất chất lượng và đặc điểm sản phẩm; lõi chung chưa có bước này. | **Chấp thuận nhánh riêng** theo nhóm SKU, giữ nguyên các bước bán hàng và công nợ chung. |
| VAR-02 | Một số đơn xuất khẩu cần chứng từ bổ sung trước hoàn tất. | Có bộ chứng từ bắt buộc theo loại giao dịch và yêu cầu được bộ phận phụ trách xác nhận. | **Chấp thuận nhánh riêng** theo loại giao dịch; duy trì quy tắc nguồn chứng từ và người kiểm tra. |
| VAR-03 | Chi nhánh C muốn nhập lại đơn đã duyệt vào Excel và chờ trưởng đơn vị ký giấy như trước. | Không chứng minh được khác biệt pháp lý hoặc kiểm soát chưa được đáp ứng bởi ERP; tạo nhập liệu trùng. | **Không chấp thuận biến thể**; cấu hình phê duyệt điện tử chung, đào tạo và giám sát việc bỏ Excel. |
| VAR-04 | Hai kho dùng hai đối tác vận chuyển với mã trạng thái khác nhau. | Khác biệt ở API của hệ thống ngoài, mục tiêu giao hàng và đối soát chung. | **Giữ một quy trình giao hàng**, dùng mapping/trình chuyển đổi riêng cho từng đối tác. |

Các quyết định chỉ là **minh họa có giả định**. Nếu kiểm tra thực tế phát hiện giấy ký ở VAR-03 là yêu cầu bắt buộc chưa được ERP đáp ứng, phải đánh giá lại thay vì bác bỏ theo cảm tính.

### 9.3. Quy trình chuẩn và nhánh biến thể sau thiết kế

**Lõi chung cho 1.000 đơn:** Nhận đơn hợp lệ → kiểm tra khách hàng và điều kiện tín dụng → phê duyệt theo cùng bộ quy tắc → chuẩn bị xuất/giao hàng → ghi nhận hóa đơn và công nợ → đối soát và kết thúc.

**VAR-01 (200 đơn):** Tại bước chuẩn bị xuất, ERP yêu cầu chọn đúng lô, kiểm tra hạn dùng và ghi lại lô đã xuất; không tạo quy trình kế toán riêng.

**VAR-02 (100 đơn):** Khi loại giao dịch yêu cầu chứng từ xuất khẩu, ERP bổ sung checklist và vai trò kiểm tra trước bước hoàn tất; quy tắc định khoản và đối soát được đánh giá thống nhất với tài chính.

**VAR-03 bị loại:** Việc in và ký giấy không trở thành một bước bắt buộc của To-Be; thay bằng quy tắc duyệt và audit trail trong ERP, đồng thời có kế hoạch đào tạo cho đơn vị C.

**VAR-04 xử lý ở tích hợp:** Mỗi đối tác chuyển trạng thái khác nhau vào các mã trạng thái chung; cảnh báo và đối soát khi đồng bộ lỗi phải được kiểm thử.

### 9.4. Tính thử các KPI sau khi thiết kế

Giả sử trong **1.000 giao dịch được quan sát sau go-live**, cả 1.000 đơn đều đi qua các bước lõi trong ERP. Số đơn kích hoạt nhánh riêng đúng như cơ cấu trên, không có giao dịch chồng nhóm:

| Chỉ số | Cách tính | Kết quả minh họa |
|---|---|---:|
| Tỷ lệ giao dịch dùng lõi chuẩn | 1.000 / 1.000 × 100% | **100%** |
| Tỷ lệ đơn theo luồng mặc định | 700 / 1.000 × 100% | **70%** |
| Tỷ lệ đơn theo VAR-01 | 200 / 1.000 × 100% | **20%** |
| Tỷ lệ đơn theo VAR-02 | 100 / 1.000 × 100% | **10%** |
| Số biến thể nghiệp vụ được phê duyệt trong ví dụ | VAR-01 và VAR-02 | **2** |

**Không được diễn giải 70% theo luồng mặc định là “chỉ chuẩn hóa được 70%”**. Với định nghĩa đã chốt, cả hai biến thể đều tuân thủ lõi O2C chung, nên tỷ lệ lõi chuẩn có thể là 100%. Tuy nhiên, nếu phát hiện 30 đơn trong tháng được xử lý ngoài ERP thì phải đưa các đơn này vào mẫu số của chỉ số áp dụng ERP, thay vì mặc định cả 1.000 đơn đã đi đúng luồng.

Giả sử thời gian xử lý đơn trung bình trước thiết kế là **2,5 ngày làm việc** và doanh nghiệp đặt **mục tiêu** còn 1,8 ngày sau ba tháng vận hành. Đây chỉ là mục tiêu; chưa thể coi đã đạt nếu chưa có số liệu thực tế cùng định nghĩa điểm bắt đầu và điểm kết thúc.

### 9.5. Kiểm thử những trường hợp dễ bị bỏ sót

| Kịch bản | Kiểm tra mong đợi |
|---|---|
| Đơn thường, đủ hạn mức, hàng không quản lý lô. | Đi qua luồng mặc định, ghi nhận đơn và công nợ đúng. |
| Đơn có hàng quản lý lô, lô hết hạn. | Bị ngăn xuất theo quy tắc chất lượng; có thông báo và dấu vết. |
| Đơn thuộc nhóm cần chứng từ, thiếu tài liệu bắt buộc. | Giữ ở trạng thái phù hợp, không bỏ qua bước kiểm soát. |
| Một đơn vừa chứa hàng có hạn sử dụng vừa cần chứng từ bổ sung. | **Cả hai điều kiện** phải được áp dụng, kể cả khi hiếm gặp trong số liệu giả định. |
| Đơn vượt hạn mức, người bán không có quyền tự phê duyệt. | Bị chặn đúng; người có quyền duyệt mới có thể tiếp tục. |
| Đối tác giao hàng gửi trùng hoặc gửi lại trạng thái. | Không tạo trùng giao dịch/ghi nhận giao hàng; log đối soát còn đủ. |
| Thay đổi đơn sau khi đã được phê duyệt. | Kiểm tra lại những điều kiện liên quan theo chính sách đã duyệt, không giữ phê duyệt không còn hợp lệ. |
| Đơn có dữ liệu sản phẩm thiếu nhóm kiểm soát lô. | Có quy tắc xử lý thiếu dữ liệu; không tự bỏ qua kiểm soát cần thiết. |

Kịch bản giao thoa nhánh rất quan trọng: **dữ liệu giả định không trùng nhóm không có nghĩa hệ thống được phép bỏ qua trường hợp giao thoa trong tương lai**.

### 9.6. Đưa quy trình thiết kế vào triển khai

Sau khi chốt To-Be, đội dự án cần nối từ **quy tắc nghiệp vụ → cấu hình/extension → quyền → dữ liệu nguồn → SIT/UAT → đào tạo → cutover → hỗ trợ**. Ví dụ với VAR-01, nếu cấu hình lô đã hoàn thành nhưng dữ liệu SKU chưa được gán nhóm kiểm soát chính xác, đơn hàng có thể vẫn đi sai nhánh. Vì vậy phải đối soát dữ liệu trước go-live và kiểm tra giao dịch sau chuyển đổi.

Với VAR-02, cần theo dõi thay đổi mẫu chứng từ và việc cập nhật quy định/điều khoản hợp đồng; không giả định danh sách chứng từ là cố định mãi mãi. Với VAR-04, nếu tích hợp vận chuyển lỗi, quy trình hỗ trợ phải chỉ rõ ai kiểm tra trạng thái, xử lý gửi lại và ngăn trùng giao hàng.

## 10. Đầu ra tài liệu và chuyển giao sang các bước triển khai ERP

Thiết kế To-Be chỉ có ích nếu trở thành **đầu vào kiểm chứng được** cho cấu hình, dữ liệu, tích hợp và nghiệm thu. Một bộ hồ sơ hoàn chỉnh có thể gồm:

| Hồ sơ | Mục đích | Người xác nhận điển hình |
|---|---|---|
| **Process architecture** và danh mục L0–L4 | Thống nhất phạm vi, mã quy trình, chủ sở hữu và quan hệ đầu cuối. | Global process owner và PM. |
| **To-Be process map** có vai trò và các nhánh | Chứng minh luồng chuẩn, điều kiện rẽ nhánh, ngoại lệ và kết quả. | Chủ quy trình và đại diện các đơn vị. |
| **Business rule catalog** | Định nghĩa điều kiện, dữ liệu, ngưỡng, vai trò, hành vi lỗi. | Nghiệp vụ, tài chính/kiểm soát, kiến trúc sư. |
| **Variant register** | Lưu căn cứ, quyết định, phạm vi áp dụng, hiệu lực và kiểm tra lại. | Chủ quy trình và ban thiết kế/CCB. |
| **Fit–gap và solution design** | Ánh xạ yêu cầu với cấu hình chuẩn, extension, tích hợp hoặc việc thay đổi cách làm. | Solution architect, nghiệp vụ, IT. |
| **Data dictionary và mapping** | Chuẩn dữ liệu chung, quy tắc chuyển đổi và đối soát. | Chủ dữ liệu, nhóm migration và tài chính. |
| **Role/SoD matrix** | Phân quyền theo nhiệm vụ và phạm vi tổ chức; kiểm soát các xung đột. | Nghiệp vụ, kiểm soát nội bộ, IT. |
| **Requirement-to-test traceability** | Kết nối các rule và biến thể với ca SIT/UAT, kết quả và lỗi. | Nhóm kiểm thử và chủ quy trình. |
| **Training/cutover/hypercare plan** | Giúp đơn vị dùng đúng nhánh, chuyển đổi an toàn và được hỗ trợ sau go-live. | PM, key user, IT vận hành. |

### 10.1. Kiểm thử và nghiệm thu theo ma trận phạm vi

Phải chọn mẫu kiểm thử **theo điều kiện biến thể**, không chỉ theo tên đơn vị. Cùng một chi nhánh có thể phát sinh đơn thường, đơn có hàng cần kiểm soát lô và đơn cần chứng từ bổ sung. Ma trận test nên kết hợp:

1. **Đơn vị/pháp nhân/kho** áp dụng.
2. **Loại giao dịch và nhóm sản phẩm** kích hoạt.
3. **Vai trò và mức quyền** của người thực hiện.
4. **Trạng thái dữ liệu** (đầy đủ, thiếu, trùng, sai, đến muộn).
5. **Kết quả mong đợi và kiểm soát** ở từng điểm chuyển.
6. **Tích hợp và ngoại lệ** gồm phản hồi lỗi, thử gửi lại, kiểm thử hồi quy.

Nên kiểm tra cả những vùng **không có biến thể** để đảm bảo cấu hình mới không làm thay đổi luồng chuẩn. Với các kiểm soát trọng yếu, chủ quy trình và bộ phận kiểm soát cần xác nhận UAT; lỗi còn lại phải được phân loại và xử lý trước quyết định go/no-go.

### 10.2. Cutover và hỗ trợ sau go-live

Khi chuyển đổi hệ thống, phân loại **giao dịch đang mở** theo trạng thái và quy trình To-Be áp dụng. Các bước cần làm rõ: đơn nào được chuyển, phê duyệt cũ có còn hợp lệ, mã hàng nào cần kích hoạt kiểm tra lô, giao dịch nào phải đồng bộ lại, dữ liệu nào cần đối soát và người nào có quyền xử lý lỗi.

Trong **hypercare**, nên theo dõi riêng:

- Giao dịch đi sai nhánh hoặc bị chặn vì tham số chưa đúng.
- Người dùng xử lý ngoài ERP do chưa hiểu quy trình mới.
- Sai khác dữ liệu chủ hoặc mapping làm kích hoạt biến thể sai.
- Lỗi quyền/phê duyệt hoặc giao diện gây kẹt giao dịch.
- Chi phí hỗ trợ và tỷ lệ lỗi lặp lại theo mã biến thể.

Những quan sát này giúp phân biệt **lỗi triển khai**, **nhu cầu đào tạo** và **biến thể thực sự cần điều chỉnh**. Nếu cần sửa baseline To-Be đã duyệt, quay lại quy trình CR phù hợp và cập nhật tài liệu cùng ca kiểm thử.

## 11. Những sai lầm thường gặp khi chuẩn hóa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Lấy As-Is của đơn vị lớn nhất làm “chuẩn” mà không đánh giá các đơn vị khác. | Bỏ sót luồng khác biệt quan trọng và tạo phản ứng chống đối. | Khảo sát mẫu thống nhất, kiểm tra giá trị và rủi ro của từng khác biệt. |
| Giữ mọi đặc thù vì “đang vận hành ổn”. | Nhân bản cấu hình, đào tạo, báo cáo và tăng gánh nặng nâng cấp. | Yêu cầu bằng chứng và sử dụng các cổng sàng lọc biến thể. |
| Ép bỏ biến thể có căn cứ pháp lý, chất lượng hoặc kiểm soát. | Rủi ro không tuân thủ và sai lệch nghiệp vụ. | Xác minh điều kiện bắt buộc, thiết kế nhánh hợp lệ, kiểm soát và phê duyệt. |
| Chỉ vẽ happy path; bỏ qua lỗi và giao dịch đang mở. | UAT không đại diện, cutover và hỗ trợ dễ thất bại. | Bổ sung nhánh lỗi, ngoại lệ, trả lại, hủy, gửi lại và kiểm thử hồi quy. |
| Sao chép toàn bộ quy trình cho từng chi nhánh. | Khó biết bước nào là chung, thay đổi một nơi gây lệch nhiều nơi. | Mô hình lõi chung và rule/nhánh theo điều kiện cụ thể. |
| Dùng nhiều mã dữ liệu và trạng thái cho cùng khái niệm. | Báo cáo hợp nhất sai, giao dịch qua tích hợp bị lệch. | Chuẩn danh mục và mapping có chủ sở hữu, đối soát theo nguồn. |
| Coi biến thể chỉ là vấn đề cấu hình. | Thiếu phân quyền, dữ liệu, SIT/UAT, hướng dẫn và hỗ trợ. | Đánh giá tác động xuyên phân hệ ERP trong mỗi quyết định. |
| Không đặt người sở hữu và kỳ rà soát. | Biến thể tạm trở thành vĩnh viễn, không ai chịu trách nhiệm. | Variant register, phiên bản, hiệu lực, ngày xem xét lại và quyết định ngừng. |
| Đo số biến thể càng ít càng tốt. | Có thể xóa nhầm kiểm soát bắt buộc hoặc che vấn đề vận hành. | Đo hiệu lực lõi, tỷ lệ sai nhánh, KPI nghiệp vụ và rủi ro song song. |

## 12. Bài tập áp dụng và tự đối chiếu

### Tình huống

Một doanh nghiệp có **hai pháp nhân**, cùng dùng ERP cho mua hàng và kế toán. Pháp nhân A có bước kiểm tra chất lượng cho nhóm nguyên liệu đặc biệt; pháp nhân B duyệt mọi đơn mua dưới 5 triệu đồng qua ba cấp vì quy trình cũ. Cả hai nơi đang sử dụng mã nhà cung cấp khác nhau cho cùng nhà cung cấp, dẫn đến khó tổng hợp công nợ. Sau khi ký thiết kế, B tiếp tục yêu cầu giữ hệ thống phê duyệt qua email bên ngoài ERP.

Hãy xác định:

1. Điểm nào có thể là **biến thể chính đáng**, điểm nào nên chuẩn hóa về lõi chung? Bằng chứng nào cần trước khi ra quyết định?
2. Quy tắc nào nên được cấu hình theo **nhóm nguyên liệu, giá trị đơn và vai trò**, thay vì nhân bản toàn bộ P2P cho từng pháp nhân?
3. Vì sao đồng nhất quy trình duyệt mà vẫn giữ mã nhà cung cấp trùng có thể khiến số liệu hợp nhất không đúng? Cần làm gì trước di chuyển dữ liệu?
4. Đề nghị duyệt qua email của B sau khi chốt thiết kế cần được xử lý ra sao?
5. Nêu ít nhất bốn trường hợp UAT cần kiểm tra trước go-live.

### Gợi ý tự đối chiếu

1. **Kiểm tra chất lượng cho nhóm nguyên liệu đặc biệt** có thể là biến thể hợp lệ nếu có tiêu chí chất lượng/rủi ro được chủ quy trình xác nhận; **ba cấp duyệt mọi đơn nhỏ** cần chứng minh lợi ích hoặc quy định bắt buộc, nếu không thường nên thay bằng ma trận ngưỡng và vai trò chung.
2. Định nghĩa nhóm vật tư yêu cầu kiểm tra, ngưỡng phê duyệt theo giá trị và vai trò, trường hợp thiếu dữ liệu, quy tắc chuyển tiếp và dấu vết phê duyệt; dùng chung các bước đặt mua–nhận hàng–đối chiếu hóa đơn.
3. Một nhà cung cấp có nhiều mã có thể làm phân tán công nợ và đối soát; cần làm sạch, thống nhất khóa nhận diện/ánh xạ, xác định chủ sở hữu và đối soát số dư trước–sau migration.
4. Trước hết đối chiếu baseline và lý do kinh doanh. Nếu là thay đổi đã chốt, đưa qua **quy trình CR**, đánh giá quyền phê duyệt, audit trail, tích hợp, chi phí, lịch và rủi ro; không tự vận hành qua email chỉ vì thói quen.
5. UAT nên bao gồm: đơn mua thường trong ngưỡng; đơn vượt ngưỡng; nguyên liệu cần kiểm tra chất lượng đạt/không đạt; người không có quyền cố duyệt; hóa đơn trùng; mã nhà cung cấp được hợp nhất; chứng từ bị trả lại hoặc giao diện lỗi.

## 13. Checklist trước khi chốt chuẩn quy trình đích

- [ ] Phạm vi pháp nhân, đơn vị, kho, phân hệ và chuỗi giá trị đã được chốt.
- [ ] As-Is được thu thập theo cùng mẫu và có bằng chứng về khối lượng giao dịch, lỗi, kiểm soát.
- [ ] Quy trình lõi To-Be có mã, sơ đồ, chủ sở hữu, điểm đầu/cuối, vai trò và kết quả.
- [ ] Các biến thể đề xuất được phân loại theo căn cứ, lợi ích, điều kiện kích hoạt và phạm vi.
- [ ] Đã đánh giá các phương án chuẩn hóa, cấu hình, extension hoặc giải pháp tạm.
- [ ] Mỗi biến thể còn giữ có quyết định, phiên bản, hiệu lực, người quản lý và kỳ rà soát.
- [ ] Có business rule kiểm thử được; bao gồm điều kiện lỗi, thiếu dữ liệu và giao thoa nhánh.
- [ ] Dữ liệu chủ, đơn vị đo, trạng thái giao dịch, phân quyền và SoD đã được chuẩn hóa/ánh xạ.
- [ ] Tích hợp và báo cáo dùng chung định nghĩa dữ liệu, cơ chế xử lý lỗi và đối soát.
- [ ] Các yêu cầu được truy vết từ To-Be đến cấu hình, SIT/UAT và tiêu chí nghiệm thu.
- [ ] Kế hoạch di chuyển dữ liệu, cutover, đào tạo và hỗ trợ sau go-live đã bao phủ các biến thể.
- [ ] KPI lõi chung, tỷ lệ sai nhánh và hiệu quả nghiệp vụ có baseline, cách đo, người sở hữu.

**Điểm cần ghi nhớ:** Thiết kế To-Be của ERP thành công khi doanh nghiệp có **một chuẩn vận hành chung đủ rõ để cấu hình, kiểm thử, đào tạo và đo lường**, đồng thời **chỉ giữ những biến thể có căn cứ và được quản trị đến hết vòng đời**. Sự khác biệt phải được mô tả thành quy tắc, có chủ sở hữu và bằng chứng, được đánh giá tác động đến dữ liệu, tích hợp, quyền, kiểm thử và vận hành; nhờ đó ERP vừa hỗ trợ nhu cầu thực tế vừa không trở thành tập hợp các hệ thống riêng lẻ.
