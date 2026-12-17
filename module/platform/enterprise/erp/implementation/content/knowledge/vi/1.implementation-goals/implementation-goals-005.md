# Đường cơ sở KPI và cách đo giá trị trước hoặc sau chuyển đổi ERP

## 1. Vì sao triển khai ERP phải bắt đầu bằng đường cơ sở?

Trong một dự án ERP, hoàn thành cấu hình, di chuyển dữ liệu, kiểm thử liên phòng ban và đưa hệ thống vào vận hành là **kết quả triển khai**. Doanh nghiệp còn phải trả lời câu hỏi lớn hơn: *quy trình có tốt lên không, tốt lên bao nhiêu và bằng chứng nằm ở đâu?* Đường cơ sở KPI (KPI baseline) là điểm tham chiếu đã được đo, kiểm tra và thống nhất **trước khi thay đổi hệ thống**, giúp trả lời câu hỏi đó sau chuyển đổi.

Ví dụ, nếu bộ phận kho cho biết ERP mới đã rút ngắn thời gian xử lý đơn hàng, cần biết thời gian trước đây là bao nhiêu, bắt đầu và kết thúc tính từ sự kiện nào, xét những đơn nào, so sánh trong giai đoạn nào. Nếu không có các quy tắc này, báo cáo “nhanh hơn 30%” có thể chỉ phản ánh việc đổi cách ghi nhận thời gian hoặc đổi cơ cấu đơn hàng.

Đối với phạm vi **ERP_IMPLEMENTATION** — từ lựa chọn giải pháp, khảo sát chênh lệch, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban cho đến nghiệm thu và hỗ trợ vận hành — KPI cần theo dõi đồng thời hai lớp:

- **Hiệu quả nghiệp vụ:** thời gian chu trình, độ chính xác, mức tồn kho, công sức xử lý thủ công, chất lượng giao hàng và chi phí phát sinh.
- **Mức sẵn sàng và chất lượng chuyển đổi:** dữ liệu đối soát, giao dịch qua tích hợp, quyền truy cập, mức sử dụng ERP, độ ổn định sau go-live. Đây là điều kiện để các kết quả nghiệp vụ đáng tin cậy và duy trì được.

### Kết quả học tập

Sau bài này, người học có thể thiết lập một bộ KPI có định nghĩa đo lường rõ ràng; chốt đường cơ sở trước go-live; tổ chức đo sau chuyển đổi theo cùng tiêu chuẩn; tính chênh lệch và chuẩn hóa theo khối lượng; phân biệt lợi ích tiềm năng với giá trị tài chính đã xác nhận; và lập cơ chế chịu trách nhiệm đối với số liệu.

## 2. Phân biệt mục tiêu, KPI, baseline và bằng chứng tạo giá trị

| Khái niệm | Ý nghĩa | Ví dụ trong ERP |
|---|---|---|
| Mục tiêu nghiệp vụ | Thay đổi doanh nghiệp kỳ vọng đạt được | Rút ngắn xử lý đơn hàng và giảm sửa chứng từ. |
| KPI | Đại lượng có công thức, đơn vị, phạm vi và chu kỳ đo | Giờ thao tác thủ công trên 1.000 đơn hàng đủ điều kiện. |
| Baseline | Giá trị KPI của giai đoạn trước khi chuyển đổi, đã chốt | 100 giờ/1.000 đơn trong ba tháng trước go-live. |
| Target | Ngưỡng mong muốn, gắn thời hạn và chủ sở hữu | Tối đa 65 giờ/1.000 đơn vào cuối tháng thứ ba vận hành ổn định. |
| Actual | Giá trị thực đo theo cùng quy tắc | 53,33 giờ/1.000 đơn trong ba tháng sau ổn định. |
| Benefit | Tác động tạo ra, có giả định và cách xác nhận | 630 giờ công/tháng được giải phóng ở sản lượng hiện tại; chưa mặc nhiên là tiền tiết kiệm. |

**KPI không phải một con số đứng riêng lẻ.** Mỗi KPI cần một “hồ sơ đo lường” quy định: tên, ý nghĩa, công thức, tử số/mẫu số, đơn vị, chiều tốt hơn (tăng hay giảm), thời điểm ghi nhận, hệ thống nguồn, điều kiện loại trừ, chiều phân tích, tần suất, người chịu trách nhiệm, baseline, target và cách kiểm tra chất lượng dữ liệu.

Hai nhóm kết quả nên được báo cáo tách biệt. **Go-live thành công** có thể nghĩa là các bút toán cân đối, luồng tích hợp hoạt động và nghiệp vụ trọng yếu tiếp tục xử lý. **Giá trị kinh doanh được hiện thực hóa** đòi hỏi các KPI nghiệp vụ thay đổi có ý nghĩa, sau khi xử lý yếu tố mùa vụ, sản lượng và các thay đổi ngoài ERP. Thành công ở nhóm đầu không tự động chứng minh thành công ở nhóm sau.

## 3. Chọn KPI theo quy trình và thiết kế cách đo

Không nên chỉ lấy KPI có sẵn trong dashboard của nhà cung cấp. Bắt đầu từ vấn đề trong khảo sát hiện trạng và các quy trình liên phòng ban như order-to-cash (bán hàng → kho → giao hàng → kế toán), procure-to-pay (mua hàng → nhận hàng → đối chiếu hóa đơn → thanh toán), record-to-report (ghi sổ → khóa sổ → báo cáo). Với mỗi vấn đề, chọn một chỉ số đầu ra và một vài chỉ số giải thích nguyên nhân; tránh bộ chỉ số quá lớn khiến không ai chịu trách nhiệm.

### Từ điển KPI mẫu

| KPI | Định nghĩa/công thức | Nguồn và chủ sở hữu gợi ý | Lưu ý so sánh |
|---|---|---|---|
| Thời gian hoàn tất đơn hàng | Trung vị (P50) và phân vị 90 (P90) của `thời điểm xác nhận giao hàng − thời điểm nhận đơn hợp lệ`; đơn vị giờ/ngày | Đơn bán, WMS/vận chuyển; trưởng vận hành | Quy định rõ đơn hủy, đơn giao nhiều đợt và múi giờ. Không đổi điểm bắt đầu/kết thúc giữa hai kỳ. |
| Giao hàng đúng hạn, đủ lượng (OTIF) | `Số đơn đủ điều kiện được giao đúng hạn **và** đủ lượng / Tổng số đơn đủ điều kiện × 100%` | OMS/WMS và cam kết giao hàng; trưởng logistics | Chốt thời hạn cam kết theo quy tắc thống nhất; công bố các trường hợp loại trừ. |
| Độ chính xác tồn kho | `Số dòng SKU–vị trí kiểm đếm khớp số lượng theo ngưỡng đã định / Tổng dòng SKU–vị trí được kiểm đếm × 100%` | Biên bản kiểm kê và tồn sổ; quản lý kho | Duy trì cách chọn mẫu, ngưỡng dung sai và thời điểm chụp số liệu. |
| Hóa đơn đúng ngay lần đầu | `Số hóa đơn được ghi nhận không cần sửa/đảo do lỗi nhập hoặc đối chiếu / Tổng hóa đơn đủ điều kiện × 100%` | AP/AR, nhật ký sửa chứng từ; kế toán trưởng | Phân biệt sửa do lỗi dữ liệu với điều chỉnh nghiệp vụ hợp lệ. |
| Giờ làm việc thủ công/1.000 đơn | `Tổng giờ tác nghiệp thủ công đủ điều kiện / Số đơn đủ điều kiện × 1.000` | Nhật ký tác nghiệp, khảo sát thời gian, task log; trưởng quy trình | Dùng cùng danh sách công việc; đo đủ cả thao tác ngoài hệ thống. |
| Tỷ lệ giao dịch qua ERP | `Số giao dịch thuộc phạm vi được xử lý qua ERP / Tổng giao dịch thuộc phạm vi × 100%` | Log ERP cùng đối chiếu kênh ngoại lệ; quản trị ứng dụng | Không coi tỷ lệ đăng nhập là tỷ lệ sử dụng thực tế; kiểm tra xử lý ngoài Excel/email. |
| Tỷ lệ bản ghi chuyển đổi khớp | `Số bản ghi thuộc phạm vi đối soát khớp theo khóa và các trường bắt buộc / Tổng bản ghi thuộc phạm vi đối soát × 100%` | Dữ liệu nguồn, staging, ERP đích; trưởng migration và chủ dữ liệu | Nêu riêng bản ghi loại trừ, thiếu khóa, trùng hoặc chênh lệch; không chỉ đối chiếu tổng số dòng. |
| Chênh lệch số dư kiểm soát | `Số dư/tổng tiền tại nguồn − số dư/tổng tiền tại ERP đích` theo từng sổ, tài khoản, kỳ và đơn vị tiền tệ | Sổ phụ, tổng hợp và bảng đối soát; kế toán trưởng | Ngưỡng nghiệm thu cho các số dư trọng yếu thường là **0 chênh lệch chưa giải thích**; mọi ngoại lệ cần phê duyệt. |

Ở các KPI dạng tỷ lệ, hãy công bố cả **tử số và mẫu số**, ví dụ `12.960/13.500 = 96%`, vì cùng 96% nhưng quy mô 100 đơn và 100.000 đơn mang độ tin cậy và tác động khác nhau. Đối với thời gian chu trình, chỉ dùng trung bình có thể che các đơn bị treo lâu; trung vị và P90 cho thấy cả trải nghiệm thông thường lẫn nhóm chậm nhất. Đối với KPI tiền tệ, ghi rõ đồng tiền, thuế, tỷ giá và kỳ kế toán.

Không có một ngưỡng “tốt” áp dụng cho mọi doanh nghiệp. Target phải dựa trên baseline, năng lực quy trình, rủi ro vận hành và cam kết của các bộ phận; được chủ quy trình phê duyệt trước khi dùng để nghiệm thu lợi ích.

## 4. Chốt baseline trước khi triển khai hoặc go-live

### Bước 1 — Xác định phạm vi so sánh

Liệt kê pháp nhân, chi nhánh, kho, kênh bán, nhóm hàng, nhóm người dùng, loại chứng từ và các quy trình nằm trong đợt chuyển đổi. Ghi rõ những nơi chưa triển khai ERP, đang chạy song song hoặc dùng hệ thống vệ tinh. Ví dụ, nếu đợt một chỉ áp dụng cho hai kho, KPI của toàn bộ sáu kho sẽ làm loãng kết quả và không phản ánh đúng mức tác động.

### Bước 2 — Chọn giai đoạn đại diện

Với quy trình có dữ liệu đủ ổn định, có thể lấy ít nhất **ba tháng liên tiếp trước go-live** làm baseline ban đầu; nếu có mùa vụ rõ, bổ sung kỳ tương ứng của năm trước hoặc khoảng thời gian dài hơn. “Ba tháng” là gợi ý thực hành, không phải chuẩn bắt buộc. Không dùng một tuần bất thường có nhiều đơn tồn làm đại diện cho cả năm.

Ghi lại sự kiện tác động tới baseline: chương trình khuyến mãi, đổi chính sách giao hàng, tăng/giảm nhân sự, thay kho, giá đầu vào, thay đổi nhà cung cấp, yêu cầu tuân thủ mới. Các sự kiện này là biến giải thích khi phân tích sau triển khai.

### Bước 3 — Khóa định nghĩa và kiểm tra nguồn

Đối chiếu dữ liệu từ nghiệp vụ với hệ thống trước khi chuyển đổi. Ví dụ: số đơn từ ứng dụng bán hàng phải giải thích được chênh lệch với đơn trong hệ thống kho; hóa đơn phải đối chiếu được với sổ kế toán; timestamp phải dùng cùng múi giờ. Kiểm tra dữ liệu thiếu, trùng khóa, trạng thái không hợp lệ, sự kiện đến muộn, bản ghi hoàn/hủy và các lần điều chỉnh. Nếu chỉ số không đo đáng tin cậy được, ghi `chưa có baseline xác thực` cùng kế hoạch đo thủ công tạm thời; không tự tạo con số mục tiêu thay cho dữ liệu thực tế.

### Bước 4 — Phê duyệt “ảnh chụp” baseline

Lưu dữ liệu trích xuất hoặc truy vấn có phiên bản, ngày chốt, bộ lọc, công thức, số dòng và người xác nhận. Trưởng nghiệp vụ xác nhận định nghĩa; data/BI xác nhận phép tính và đường dẫn dữ liệu; tài chính xác nhận các yếu tố chi phí. Đóng băng bản chốt để mọi báo cáo sau go-live dùng cùng điểm tham chiếu. Nếu buộc phải điều chỉnh vì phát hiện lỗi, duy trì cả phiên bản cũ lẫn mới và lý do điều chỉnh.

Một hồ sơ KPI tối thiểu có thể ghi như sau:

```yaml
kpi_id: ORDER_MANUAL_HOURS_PER_1000
name: Giờ thao tác thủ công trên 1000 đơn hợp lệ
scope: Hai kho triển khai ERP trong đợt 1
numerator: Tổng giờ thao tác nhập liệu, kiểm tra và đối soát thủ công
denominator: Số đơn đã hoàn tất thuộc phạm vi
formula: numerator / denominator * 1000
unit: giờ/1000 đơn
direction: lower_is_better
baseline_period: Ba tháng trọn vẹn trước go-live
baseline_value: 100
target: 65
target_due: Kết thúc tháng thứ ba vận hành ổn định
source: Nhật ký tác nghiệp đã đối chiếu với hệ thống đơn hàng
owner: Trưởng vận hành
approver: Chủ quy trình và đại diện tài chính
```

Đây là **mẫu hồ sơ đo lường minh họa**, không phải cấu hình bắt buộc của ERP. Đội dự án có thể lưu trong danh mục KPI, kho dữ liệu hoặc tài liệu kiểm soát thay đổi phù hợp với hệ thống quản trị đang dùng.

## 5. Thiết kế phép đo sau chuyển đổi

Giai đoạn cutover thường làm thay đổi cách tạo mã, trạng thái chứng từ, tên trường dữ liệu và thời điểm ghi nhận. Vì vậy, cần nối **ý nghĩa sự kiện nghiệp vụ** giữa hệ thống cũ và mới, không chỉ ánh xạ tên cột. Nếu hệ thống cũ đóng đơn khi xuất kho nhưng ERP mới đóng khi khách nhận hàng, chu trình đo sẽ dài ra dù vận hành không hề chậm hơn; phải chọn cùng một mốc nghiệp vụ hoặc tái tính baseline tương thích và ghi lại việc điều chỉnh.

| Giai đoạn | Việc đo lường và quyết định |
|---|---|
| Trước go-live | Hoàn tất baseline, target, từ điển KPI, phân quyền truy cập số liệu, dữ liệu kiểm soát và danh sách ngoại lệ. |
| Cutover và chạy song song (nếu có) | Ưu tiên đối soát số dư, bản ghi, số lượng giao dịch, luồng tích hợp và chứng từ chưa hoàn tất. Lưu riêng giao dịch phát sinh lặp ở hai hệ thống để tránh đếm đôi. |
| Hypercare (giai đoạn hỗ trợ ổn định sau go-live) | Theo dõi hằng ngày các KPI an toàn vận hành: lỗi tích hợp, backlog, dữ liệu chênh lệch, giao dịch thất bại, quyền sai. Gắn nhãn các ngày có gián đoạn để phân tích; không mặc nhiên loại chúng khỏi mọi báo cáo. |
| Sau ổn định | Đo KPI nghiệp vụ theo cùng phạm vi, cùng công thức, đồng thời ghi số lượng giao dịch, cơ cấu sản phẩm, nhân lực và sự kiện ngoài ERP. |
| Đánh giá lợi ích định kỳ | So baseline–actual–target, kiểm tra yếu tố gây nhiễu, xác nhận tiền tiết kiệm và quyết định hành động cải tiến. |

Một lịch minh họa: dùng ba tháng trước go-live cho baseline, theo dõi 30 ngày đầu như giai đoạn hypercare, rồi tổng hợp ba tháng kế tiếp để đánh giá hiệu quả. Khoảng hypercare và kỳ đo sau phải do dự án chốt trước; không chọn lại mốc chỉ vì con số đẹp hơn. Báo cáo vẫn phải cho thấy toàn bộ thời gian từ go-live, bao gồm cả giai đoạn chưa ổn định.

Khi xây dashboard, áp dụng các quy tắc sau:

1. **Một định nghĩa, một công thức có phiên bản:** mọi phòng ban dùng cùng KPI ID và quy tắc xử lý hoàn, hủy, đơn giao nhiều lần hoặc giao dịch xuyên kỳ.
2. **Có khả năng truy vết:** từ con số tổng hợp truy xuống được giao dịch nguồn, mã dữ liệu và quy tắc chuyển đổi. Dùng quyền đọc phù hợp; không mở dữ liệu nhạy cảm cho toàn bộ người xem.
3. **Có phép thử đối soát:** tổng dòng, tổng giá trị, số dư tài khoản, dấu thời gian, khóa tham chiếu giữa ERP và CRM/WMS/HRM hoặc các hệ thống tích hợp phải giải thích được chênh lệch.
4. **Đo ngoại lệ:** báo cáo tỷ lệ thiếu dữ liệu, giao dịch trùng, nhập lại thủ công, tác vụ xử lý ngoài ERP và tỷ lệ giao dịch thất bại; không âm thầm bỏ chúng khỏi mẫu số.
5. **Ghi rõ mức độ tin cậy:** KPI tạm thời do ước lượng hoặc dựa trên mẫu nhỏ phải được dán nhãn và có lịch kiểm chứng.

```mermaid
flowchart TD
    A[Khảo sát vấn đề và mục tiêu nghiệp vụ] --> B[Chốt KPI, công thức, phạm vi, owner]
    B --> C[Đo và phê duyệt baseline trước go-live]
    C --> D[Ánh xạ dữ liệu cũ - mới, kiểm tra đối soát]
    D --> E[Go-live và theo dõi hypercare]
    E --> F[Đo actual sau ổn định theo cùng định nghĩa]
    F --> G[Chuẩn hóa sản lượng, phân tích yếu tố khác]
    G --> H[Xác nhận lợi ích, cập nhật kế hoạch cải tiến]
```

## 6. Ví dụ: đo giá trị ERP tại doanh nghiệp phân phối

**Tình huống giả định:** Công ty phân phối triển khai ERP cho quy trình xử lý đơn tại hai kho. Các đơn hàng được xác nhận, xuất kho và giao theo quy tắc không đổi; toàn bộ số liệu dưới đây là **minh họa đào tạo**, không phải benchmark ngành. Baseline lấy trung bình theo tháng của ba tháng trước go-live; sau chuyển đổi lấy trung bình theo tháng của ba tháng vận hành đã ổn định, không tính tháng hypercare. Hai kỳ có cùng định nghĩa đơn đủ điều kiện và cùng phạm vi hai kho.

| Chỉ số | Trước chuyển đổi | Sau ổn định | Diễn giải ban đầu |
|---|---:|---:|---|
| Số đơn đủ điều kiện/tháng | 12.000 | 13.500 | Sản lượng tăng 12,5%. |
| Tổng giờ tác nghiệp thủ công/tháng | 1.200 giờ | 720 giờ | Giờ tuyệt đối giảm, nhưng cần chuẩn hóa sản lượng. |
| Giờ thủ công/1.000 đơn | 100 giờ | 53,33 giờ | Giảm khoảng 46,67% trên cùng đơn vị sản lượng. |
| OTIF | 92% | 96% | Tăng **4 điểm phần trăm**. |
| Tỷ lệ đơn phải xử lý lại do lỗi nhập/đối soát | 2,4% | 1,2% | Giảm 1,2 điểm phần trăm, tương đương giảm 50% theo tỷ lệ tương đối. |

### Tính đúng mức cải thiện

Với KPI **càng thấp càng tốt**:

\[
\text{Tỷ lệ cải thiện} = \frac{\text{Baseline} - \text{Actual}}{\text{Baseline}} \times 100\%
\]

Với KPI **càng cao càng tốt**:

\[
\text{Tỷ lệ cải thiện} = \frac{\text{Actual} - \text{Baseline}}{\text{Baseline}} \times 100\%
\]

Với tỷ lệ phần trăm, ghi riêng **điểm phần trăm** (hiệu số trực tiếp giữa hai tỷ lệ) và **phần trăm tương đối**. OTIF từ 92% lên 96% là tăng 4 điểm phần trăm; mức tăng tương đối là `4 / 92 ≈ 4,35%`. Viết “tăng 4%” mà không nói đơn vị rất dễ gây hiểu sai.

Giờ thủ công trên 1.000 đơn trước chuyển đổi:

`1.200 / 12.000 × 1.000 = 100 giờ/1.000 đơn`.

Giờ thủ công trên 1.000 đơn sau ổn định:

`720 / 13.500 × 1.000 ≈ 53,33 giờ/1.000 đơn`.

Mức cải thiện: `(100 − 53,33) / 100 × 100% ≈ 46,67%`. Với sản lượng sau triển khai là 13.500 đơn/tháng, nếu vẫn dùng năng suất baseline thì cần `13.500 / 1.000 × 100 = 1.350 giờ/tháng`. Thực tế dùng 720 giờ, do đó **khoảng 630 giờ/tháng được giải phóng ở mức sản lượng hiện tại**.

Đây là phép quy đổi theo sản lượng, hợp lý hơn việc đơn giản lấy `1.200 − 720 = 480 giờ`, bởi hai kỳ phục vụ số đơn khác nhau. Tuy nhiên, 630 giờ chỉ là **năng lực được giải phóng** theo định nghĩa công việc đã đo; chưa phải 630 giờ giảm chi phí lao động thực trả.

### Chuyển cải thiện KPI thành giá trị

Nếu số giờ được giải phóng dùng để xử lý thêm đơn mà không tăng nhân sự, đó là **lợi ích năng suất/công suất**. Nếu công ty chứng minh đã giảm chi phí tăng ca hoặc thuê ngoài nhờ cải tiến, phần chi phí thực tránh được có thể là **lợi ích tiền mặt**. Không ghi đồng thời toàn bộ giá trị công suất và tiền lương quy đổi thành hai khoản tiết kiệm độc lập.

Xét thêm KPI sửa đơn: ở quy mô sau triển khai 13.500 đơn/tháng, tỷ lệ lỗi baseline 2,4% hàm ý khoảng `13.500 × 2,4% = 324` đơn phải xử lý lại; thực tế tỷ lệ 1,2% tương ứng `162` đơn. Chênh lệch ước tính là **162 đơn xử lý lại được tránh mỗi tháng**. Nếu một lần xử lý lại có **250.000 đồng chi phí trực tiếp phát sinh** (ví dụ phí vận chuyển bổ sung, vật tư; đã loại trừ chi phí nhân công tính ở KPI khác), giá trị tránh được *ước tính* là `162 × 250.000 = 40.500.000 đồng/tháng`. Chỉ được ghi nhận là lợi ích tiền mặt khi chủ quy trình và tài chính kiểm chứng chi phí đơn vị, hóa đơn/chứng từ thực tế và nguyên nhân lỗi đã giảm.

Nếu doanh nghiệp đánh giá hiệu quả đầu tư, cần lập sổ lợi ích phân loại rõ:

| Phân loại | Cách ghi nhận | Ví dụ |
|---|---|---|
| Lợi ích đã xác nhận bằng tiền | Chi phí thực tế giảm hoặc dòng tiền cải thiện, có xác nhận của tài chính | Chi phí thuê xử lý chứng từ giảm trên hóa đơn nhà cung cấp. |
| Năng lực/chi phí tránh được có điều kiện | Tiết kiệm giờ, nhân sự không cần tăng hoặc khoản chi dự kiến không phát sinh; công bố giả định | 630 giờ/tháng được giải phóng theo sản lượng chuẩn hóa. |
| Chất lượng và kiểm soát | Kết quả nghiệp vụ hữu ích nhưng không quy tiền tùy tiện | OTIF tăng 4 điểm phần trăm, số dư đối soát không chênh lệch. |
| Chi phí mới của ERP | Khoản phải trừ khỏi lợi ích khi tính hiệu quả kinh tế | License, cloud, vận hành tích hợp, hỗ trợ sau go-live. |

Các công thức tài chính thông dụng:

\[
\text{Lợi ích ròng kỳ} = \text{Lợi ích tiền mặt được xác nhận kỳ} - \text{Chi phí ERP tăng thêm kỳ}
\]

\[
\text{Hoàn vốn đơn giản (tháng)} = \frac{\text{Chi phí đầu tư ban đầu}}{\text{Lợi ích ròng tiền mặt bình quân tháng}}
\]

Chỉ dùng công thức hoàn vốn đơn giản khi lợi ích ròng mỗi tháng **dương và đủ ổn định**; không đưa lợi ích chưa xác nhận vào tử số hoặc mẫu số. Đối với dự án dài hạn, tài chính có thể tính thêm dòng tiền theo từng kỳ và NPV/IRR với giả định được phê duyệt. Cần tránh tính trùng giữa tiết kiệm công sức, chi phí sửa lỗi và năng lực xử lý thêm nếu các khoản dùng chung một nguồn giờ công.

### Vì sao chưa thể kết luận ERP tạo ra toàn bộ mức cải thiện?

Trong ví dụ, sản lượng tăng 12,5%. Cũng có thể có thay đổi nhân sự, tối ưu sơ đồ kho, loại bớt khách hàng giao xa hoặc thay chính sách cam kết. Do đó, báo cáo chính xác là **“KPI đo được sau chuyển đổi tốt hơn baseline”**; để gắn tác động với ERP phải có thêm bằng chứng như log tự động hóa, thay đổi số bước nhập liệu, nhóm quy trình được hưởng tính năng mới và phân tích các yếu tố khác. Nếu một kho chưa dùng ERP và điều kiện tương đồng, có thể dùng làm nhóm đối chứng tham khảo; phải kiểm tra trước mức độ tương đồng về mùa vụ, cơ cấu đơn và các thay đổi đồng thời.

## 7. Liên kết KPI với nghiệm thu, đối soát dữ liệu và vận hành

Việc đo giá trị không thể tách khỏi tiêu chí sẵn sàng chuyển đổi. Một dashboard đẹp vẫn không đáng tin nếu master data bị trùng, dữ liệu lịch sử sai hoặc giao dịch từ hệ thống vệ tinh mất trong quá trình tích hợp. Xây dựng **hai loại cổng đánh giá**:

**Cổng an toàn go-live/nghiệm thu kỹ thuật:** các quy trình thiết yếu đã chạy UAT liên phòng ban; kịch bản phân quyền theo vai trò đáp ứng yêu cầu; dữ liệu chuyển đổi đối soát theo số lượng và giá trị; chứng từ đang mở có kế hoạch xử lý; tích hợp trọng yếu được thử với lỗi, retry và tình huống ngoại lệ; có phương án cutover, rollback nếu khả thi và hỗ trợ vận hành. Ngưỡng sai lệch phải được chủ dữ liệu và tài chính phê duyệt theo mức trọng yếu; không có nguyên tắc mọi bản ghi đều được phép chênh chỉ vì KPI trung bình đạt target.

**Cổng đánh giá lợi ích sau ổn định:** dữ liệu KPI đáng tin, kỳ quan sát đủ đại diện, kết quả có so với baseline và target, chênh lệch được giải thích, tài chính xác nhận các khoản lợi ích tiền mặt và chủ quy trình nhận kế hoạch cải tiến với những KPI chưa đạt. Hai cổng có lịch đánh giá khác nhau; không nên ép hiệu quả nghiệp vụ dài hạn thành điều kiện duy nhất ở ngày go-live.

Ví dụ, tỷ lệ bản ghi đối soát 99,9% có thể nghe rất cao, nhưng 0,1% còn lại nếu chứa đơn lớn hoặc số dư kế toán trọng yếu vẫn có thể chặn nghiệm thu. Cần xem **danh sách ngoại lệ theo giá trị và mức độ rủi ro**, không chỉ tỷ lệ tổng. Tương tự, hệ thống có 100% người dùng đăng nhập nhưng giao dịch vẫn được xử lý bằng bảng tính bên ngoài thì chưa thể coi là áp dụng ERP thành công.

### Phân công trách nhiệm đo lường

| Vai trò | Trách nhiệm cụ thể |
|---|---|
| Sponsor/ban chỉ đạo | Phê duyệt mục tiêu giá trị, phạm vi và ngưỡng cần quyết định; tháo gỡ xung đột KPI liên phòng ban. |
| Chủ quy trình nghiệp vụ | Thống nhất định nghĩa, xác minh baseline và actual, giải thích thay đổi và chịu trách nhiệm cải tiến. |
| Data/BI và nhóm tích hợp | Xây đường dữ liệu, kiểm tra nguồn–đích, phiên bản công thức, tính đầy đủ và khả năng truy vết. |
| Tài chính/controlling | Kiểm chứng chi phí đơn vị, phân loại lợi ích tiền mặt, tránh tính trùng và duyệt business case cập nhật. |
| PM ERP và đội hypercare | Duy trì lịch đo, nhật ký sự cố, danh sách ngoại lệ và hành động khắc phục; chuyển giao đo lường cho vận hành thường xuyên. |

Một buổi họp lợi ích hằng tháng nên trả lời được năm câu hỏi: **KPI nào thay đổi?** **Dữ liệu có đáng tin không?** **Phần nào có thể do ERP và phần nào do yếu tố khác?** **Giá trị đã xác nhận là bao nhiêu?** **Ai xử lý chênh lệch trước kỳ tiếp theo?** Mỗi hành động cần có người phụ trách, hạn hoàn thành và chỉ số kiểm tra lại.

## 8. Những sai lầm đo lường thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt đầu đo khi đã go-live | Không còn điểm tham chiếu đáng tin cậy | Chốt dữ liệu trước thay đổi; nếu quá muộn, công bố giới hạn và chỉ dùng dữ liệu phục dựng có kiểm chứng. |
| So báo cáo hệ thống cũ với dashboard ERP mà không rà định nghĩa | Nhầm thay đổi cách ghi nhận thành cải thiện thực tế | Định nghĩa KPI độc lập với công cụ, đối chiếu sự kiện nguồn và kiểm tra vài giao dịch mẫu. |
| Dùng số tuyệt đối khi sản lượng thay đổi | Diễn giải sai năng suất và chất lượng | Chuẩn hóa theo đơn hàng, hóa đơn, dòng phiếu hoặc sản lượng thích hợp; báo cả mẫu số. |
| Loại bỏ mọi ngày có lỗi sau triển khai | KPI “đẹp” giả tạo, bỏ qua chi phí gián đoạn | Báo cáo đầy đủ kỳ từ go-live và phân tích riêng giai đoạn ổn định; giải thích quy tắc loại trừ. |
| Quy mọi thay đổi cho ERP | Business case bị thổi phồng | Ghi nhận các cải tiến đồng thời, mùa vụ và nhóm đối chứng nếu có. |
| Quy đổi toàn bộ giờ tiết kiệm thành tiền | Ghi nhận khoản tiết kiệm chưa xảy ra | Tách năng lực giải phóng, chi phí tránh được và dòng tiền đã được tài chính xác nhận. |
| Chỉ theo dõi kết quả nghiệp vụ, bỏ qua migration và tích hợp | KPI tốt tạm thời nhưng dữ liệu và vận hành thiếu an toàn | Theo dõi ngoại lệ và đối soát dữ liệu như điều kiện tin cậy của KPI. |

## 9. Bài tập tự kiểm tra

Một trung tâm phân phối ghi nhận trong giai đoạn baseline **8.000 đơn/tháng**, **640 giờ** xử lý thủ công và **90% OTIF**. Sau ERP, với cùng định nghĩa KPI và phạm vi, trung tâm ghi nhận **10.000 đơn/tháng**, **500 giờ** và **94% OTIF**. Giả định dữ liệu đã được đối soát và giai đoạn sau đã ổn định.

1. Tính giờ thao tác thủ công trên 1.000 đơn ở mỗi kỳ và tỷ lệ cải thiện.
2. Tại quy mô 10.000 đơn/tháng, số giờ công được giải phóng so với năng suất baseline là bao nhiêu?
3. OTIF tăng bao nhiêu điểm phần trăm? Có được tự kết luận toàn bộ mức tăng do ERP không?
4. Nếu thời gian lao động được giải phóng nhưng chưa làm giảm tăng ca, lương hay chi phí thuê ngoài, ghi nhận lợi ích ra sao?

<details>
<summary>Đáp án và giải thích</summary>

1. Baseline: `640 / 8.000 × 1.000 = 80 giờ/1.000 đơn`. Sau ERP: `500 / 10.000 × 1.000 = 50 giờ/1.000 đơn`. Mức cải thiện: `(80 − 50) / 80 = 37,5%`.
2. Nếu giữ năng suất baseline, 10.000 đơn cần `10.000 / 1.000 × 80 = 800 giờ`; thực tế 500 giờ nên giải phóng **300 giờ/tháng**.
3. OTIF tăng **4 điểm phần trăm**; cần kiểm tra thay đổi về cơ cấu đơn, tuyến giao, nhân lực và các yếu tố ngoài ERP trước khi quy kết nguyên nhân.
4. Ghi là **năng lực lao động được giải phóng** hoặc lợi ích phi tiền mặt có thể kiểm chứng; chưa ghi là khoản tiết kiệm tiền mặt thực hiện.

</details>

## 10. Danh mục bàn giao tối thiểu cho dự án

Trước khi chuyển quyền sở hữu từ đội triển khai sang vận hành, đảm bảo có: **(1)** danh mục KPI và công thức đã phê duyệt, **(2)** bản baseline khóa phiên bản cùng dữ liệu kiểm chứng, **(3)** mục tiêu và kỳ đo sau go-live, **(4)** mapping sự kiện nguồn–đích và báo cáo đối soát, **(5)** dashboard có phân quyền và số liệu ngoại lệ, **(6)** sổ lợi ích có xác nhận tài chính, **(7)** lịch họp kiểm tra và người sở hữu từng KPI.

Đường cơ sở có giá trị khi người đọc có thể tái lập được phép đo, hiểu vì sao kết quả thay đổi và biết quyết định nào cần thực hiện. Nó biến mục tiêu chuyển đổi ERP từ một tuyên bố kỳ vọng thành một cam kết có số liệu, trách nhiệm và bằng chứng.
